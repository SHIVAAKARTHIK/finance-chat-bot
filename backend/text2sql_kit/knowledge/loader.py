"""Load and validate the knowledge layer: table pages, joins, glossary, rules, examples; build the search index.

    python -m text2sql_kit.knowledge.loader            # validate and print a summary
    python -m text2sql_kit.knowledge.loader --write-index   # also rewrite knowledge_base/INDEX.md and CONCEPTS.md
"""
from __future__ import annotations

import argparse
import re
from collections import deque
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any

import sqlglot
import yaml
from pydantic import ValidationError
from sqlglot import exp

from ..config import CATALOG_TOKEN, KitSettings, get_settings, with_catalog
from ..config import get_profile
from . import concept_map
from .models import DEFAULT_CATALOG, Column, Example, GlossaryEntry, Join, SearchHit, SourceRule, TableMeta, TablePage
from .page import (PageFormatError, is_sample_amount_or_date, parse_columns, parse_page, parse_values,
                   without_sample_data)
from .search import BM25Index, tokenize
from .values import ValueIndex

# "gold" and "silver" in the names below are the pack's business and detail layers (pack.yaml `layers`), whatever they are called
GOLD, SILVER = get_profile().layers.business, get_profile().layers.detail
LAYERS = get_profile().layers.names
SILVER_ONLY_RULE = (f"## {SILVER.capitalize()} tables only\n- {(GOLD or '').capitalize()} tables are switched off. Write every query on {SILVER} tables. This "
                    f"replaces any rule or note that says to use {GOLD} or names a {GOLD} table.\n- {(GOLD or '').capitalize()} tables are built "
                    f"from {SILVER}, so {SILVER} holds the same facts: rebuild the measure from the {SILVER} tables and the "
                    f"business area rules. Never answer that data is not available only because a {GOLD} table is off.")
FAST_TABLES, FAST_TABLES_SILVER = 3, 5  # tables the fast path gets with and without gold
GOLD_BOOST = 1.3  # within one business area, gold ranks above silver unless the silver table matches clearly better
KNOWLEDGE_DIR = get_settings().knowledge_path  # content only, no code
DEFAULT_RBAC = get_settings().rbac_path


class KnowledgeError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("knowledge layer is invalid:\n- " + "\n- ".join(problems))
        self.problems = problems


def sql_tables(sql: str) -> set[str]:
    """Fully qualified table names (lowercase) read by a statement; CTE names are excluded."""
    tree = sqlglot.parse_one(sql, read="databricks")
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    out = set()
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if not t.db and name in ctes:
            continue
        out.add(".".join(p for p in (t.catalog, t.db, t.name) if p).lower())
    return out


def load_domains(rbac_file: Path | None) -> dict[str, str]:
    path = rbac_file or DEFAULT_RBAC
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in (data.get("domains") or {}).items()}


CLIENT_FILE = "client.yaml"  # the values that differ between clients
_VALUE_TOKEN = re.compile(r"__([A-Z][A-Z0-9_]*[A-Z0-9])__")


def client_values(root: Path) -> dict[str, str]:
    path = root / CLIENT_FILE
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None) or {}
    return {str(k): str(v) for k, v in (data.get("values") or {}).items()}


def _text(path: Path, catalog: str | None) -> str:
    """A knowledge file with the catalog token and the client's values (client.yaml) filled in. Loading with the catalog
    token itself keeps every token, which is what the generated index files need."""
    text = with_catalog(path.read_text(encoding="utf-8"), catalog)
    if catalog == CATALOG_TOKEN:
        return text
    root = path.parent if (path.parent / CLIENT_FILE).exists() else path.parent.parent
    values = client_values(root)

    def fill(match: re.Match[str]) -> str:
        name = match.group(1)
        if name == "CATALOG":
            return match.group(0)
        if name not in values:
            raise KnowledgeError([f"{path.name}: __{name}__ has no value in {CLIENT_FILE}"])
        return values[name]

    return _VALUE_TOKEN.sub(fill, text)


def _load_page(path: Path, catalog: str | None = None) -> TablePage:
    doc = parse_page(_text(path, catalog))
    meta = TableMeta.model_validate(doc.front)
    if meta.catalog == DEFAULT_CATALOG:
        meta.catalog = catalog or get_settings().databricks_catalog
    cols_section = doc.section("Columns")
    values_section = doc.section("Values")
    values = parse_values(values_section.content) if values_section else {}
    pii = set(meta.pii_columns)
    columns = [
        Column(**c, pii=c["name"] in pii,
               values=[v for v, _ in values.get(c["name"], []) if not is_sample_amount_or_date(c["name"], c["type"], v)])
        for c in (parse_columns(cols_section.content) if cols_section else [])
    ]
    body = _text(path, catalog).split("\n---", 2)[-1].lstrip("-\n")
    body = without_sample_data(body, {c.name: c.type for c in columns})  # agents read live data, not old samples
    return TablePage(meta=meta, columns=columns, body=body.strip(), path=str(path))


def _words(text: str) -> list[str]:
    """Lowercase words with simple plurals removed, for matching glossary names."""
    out = []
    for w in re.findall(r"[a-z0-9&]+", text.lower()):
        if len(w) > 3 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def _gap(at: set[int]) -> int:
    """Other words between the matched ones (0 = an exact phrase)."""
    return max(at) - min(at) + 1 - len(at)


def _find_name(words: list[str], name: list[str]) -> set[int]:
    """Positions in `words` where all words of `name` occur close together (any order, at most two others between)."""
    if not name:
        return set()
    span = len(name) if len(name) == 1 else len(name) + 2
    for start in range(len(words)):
        at: set[int] = set()
        for part in name:
            hit = next((i for i in range(start, min(start + span, len(words))) if words[i] == part and i not in at), None)
            if hit is None:
                break
            at.add(hit)
        else:
            return at
    return set()


_GLOSS_FIELD = re.compile(r"^(Aliases|Tables|Status):\s*(.*)$", re.I)


def parse_glossary(text: str) -> list[GlossaryEntry]:
    entries = []
    for block in re.split(r"^## +", text, flags=re.M)[1:]:
        lines = block.strip().splitlines()
        term, rest = lines[0].strip(), lines[1:]
        fields: dict[str, Any] = {"term": term}
        body = []
        for line in rest:
            m = _GLOSS_FIELD.match(line.strip())
            if m and not body:
                key, value = m.group(1).lower(), m.group(2)
                fields[key] = value.strip().lower() if key == "status" else [v.strip() for v in value.split(",") if v.strip()]
            else:
                body.append(line)
        fields["text"] = "\n".join(body).strip()
        entries.append(GlossaryEntry(**fields))
    return entries


class Knowledge:
    def __init__(
        self,
        tables: dict[str, TablePage],
        joins: list[Join],
        glossary: list[GlossaryEntry],
        rules: str,
        examples: list[Example],
        domains: dict[str, str],
        domain_notes: dict[str, str] | None = None,
        concepts: list[concept_map.Concept] | None = None,
    ):
        self.tables = tables
        self.joins = joins
        self.concepts = concepts or []
        self.glossary = glossary
        self.rules = rules
        self.examples = examples
        self.domains = domains
        self.domain_notes = domain_notes or {}  # business area -> rules shown only for questions about that area
        self._by_name = {}
        for tid, page in tables.items():
            for key in (tid, page.meta.fqn, page.meta.name):
                self._by_name.setdefault(key.lower(), tid)
        self.index = BM25Index({tid: self._table_tokens(p) for tid, p in tables.items()})
        self.example_index = BM25Index({e.id: tokenize(e.question) for e in examples})
        self.warnings: list[str] = []
        self.gold_off = False  # GOLD_REQUIRED=false (switch_off_gold)
        # set by use(settings); these are the values with every switch off
        self.layers_off: set[str] = set()
        self.example_match: tuple[float, float] | None = None  # (least match, match from which only the close ones are shown)
        self.prune_from = 0  # tables with this many columns or more are shown shortened (0 = never)
        self.values: ValueIndex | None = None
        self.check_values = self.resolve_values = False
        self.source_rules: dict[str, list[SourceRule]] = {}  # table id -> its rules; applied with SQL_SOURCE_RULES

    # ------------------------------------------------------------ loading

    @classmethod
    def load(cls, root: Path | str = KNOWLEDGE_DIR, *, rbac_file: Path | None = None, strict: bool = True,
             catalog: str | None = None, examples: bool = True, gold: bool = True) -> "Knowledge":
        """`catalog`: the Databricks catalog of this environment (DATABRICKS_CATALOG). The pages are written with one catalog
        token; it is replaced by this catalog everywhere they are read (default: DATABRICKS_CATALOG).
        `examples`: False skips examples.yaml (SQL_EXAMPLES_ENABLED=false), so no client-specific example reaches a prompt.
        `gold`: False (GOLD_REQUIRED=false) switches every gold table off, so queries use silver tables only."""
        root = Path(root)
        if not root.is_dir():
            raise KnowledgeError([f"knowledge folder not found: {root}. Check KNOWLEDGE_DIR (and, in the chatbot, "
                                  "that the industry pack is deployed and INDUSTRY is right)"])
        problems: list[str] = []
        tables: dict[str, TablePage] = {}
        for path in sorted((root / "tables").glob("*.md")):
            try:
                page = _load_page(path, catalog)
            except (PageFormatError, ValidationError, yaml.YAMLError) as exc:
                problems.append(f"{path.name}: {exc}")
                continue
            if path.name != f"{page.id}.md":
                problems.append(f"{path.name}: file name must be '{page.id}.md'")
            tables[page.id] = page

        joins = []
        for fname in ("joins.yaml", "joins_proposed.yaml"):  # proposals are never used by get_join_path
            data = yaml.safe_load(_text(root / fname, catalog)) if (root / fname).exists() else {}
            for j in (data or {}).get("joins", []):
                try:
                    join = Join.model_validate(j)
                except ValidationError as exc:
                    problems.append(f"{fname} {j.get('id')}: {exc}")
                    continue
                if fname == "joins_proposed.yaml" and join.status == "approved":
                    problems.append(f"{fname} {join.id}: approve a join by moving it to joins.yaml")
                    continue
                joins.append(join)

        glossary = parse_glossary(_text(root / "glossary.md", catalog)) if (root / "glossary.md").exists() else []
        rules = _text(root / "rules.md", catalog) if (root / "rules.md").exists() else ""
        ex_data = yaml.safe_load(_text(root / "examples.yaml", catalog)) if examples and (root / "examples.yaml").exists() else {}
        examples = []
        for e in (ex_data or {}).get("examples", []):
            try:
                examples.append(Example.model_validate(e))
            except ValidationError as exc:
                problems.append(f"examples.yaml {e.get('id')}: {exc}")

        notes = {p.stem: _text(p, catalog).strip() for p in sorted((root / "domains").glob("*.md"))}

        concepts, concept_problems = concept_map.load_concepts(root / "concepts", read=lambda p: _text(p, catalog))
        problems += concept_problems
        glossary += concept_map.glossary_entries(concepts)  # a term is defined once, in the concepts files or the glossary

        kb = cls(tables, joins, glossary, rules, examples, load_domains(rbac_file), notes, concepts)
        rule_data = yaml.safe_load(_text(root / "source_rules.yaml", catalog)) if (root / "source_rules.yaml").exists() else {}
        problems += kb.add_source_rules((rule_data or {}).get("rules") or [])
        errors, warnings = kb.validate()
        kb.warnings = warnings
        problems += errors
        if problems and strict:
            raise KnowledgeError(problems)
        if not gold and GOLD:  # after validation: the files are checked as written
            kb.switch_off_gold()
        return kb

    @classmethod
    def from_settings(cls, s: KitSettings) -> "Knowledge":
        return cls.load(s.knowledge_path, catalog=s.databricks_catalog, examples=s.sql_examples_enabled, gold=s.gold_required).use(s)

    def use(self, s: KitSettings) -> "Knowledge":
        """Apply the switches for finding tables, columns and values."""
        self.limit_layers([n.strip().lower() for n in s.sql_allowed_layers.split(",") if n.strip()])
        self.example_match = (s.example_min_match, s.example_close_match) if s.examples_by_relevance else None
        self.prune_from = s.prune_min_columns if s.prune_columns_enabled else 0
        self.check_values, self.resolve_values = s.sql_check_values, s.resolve_values_enabled
        if s.value_index_path is not None and (s.sql_check_values or s.resolve_values_enabled):
            self.values = ValueIndex(s.value_index_path, catalog=s.databricks_catalog, reload_s=s.value_index_reload_minutes * 60)
        return self

    def add_source_rules(self, items: list[dict[str, Any]]) -> list[str]:
        """Check and keep the rules of source_rules.yaml. Returns the problems found."""
        problems = []
        for item in items:
            where = f"source_rules.yaml {item.get('table')}"
            try:
                rule = SourceRule.model_validate(item)
            except ValidationError as exc:
                problems.append(f"{where}: {exc}")
                continue
            page = self.tables.get(rule.table)
            if page is None:
                problems.append(f"{where}: no such table page")
                continue
            if rule.kind == "partial_coverage":
                if not page.meta.entity_column:
                    problems.append(f"{where}: partial_coverage needs an entity_column on the table page")
                problems += [f"{where}: use_instead {t} has no table page" for t in rule.use_instead if t not in self.tables]
            else:
                try:
                    used = {c.name for c in sqlglot.parse_one(rule.condition, read="databricks").find_all(exp.Column)}
                except sqlglot.errors.SqlglotError:
                    used = set()
                if not used:
                    problems.append(f"{where}: default_filter needs a condition on a column of the table")
                problems += [f"{where}: column {c} is not on the table page" for c in sorted(used) if page.column(c) is None]
            self.source_rules.setdefault(rule.table, []).append(rule)
        return problems

    def limit_layers(self, names: list[str]) -> None:
        """SQL_ALLOWED_LAYERS: tables of every other layer are not searched, not shown and refused by the SQL guard."""
        if not names:
            return
        if unknown := set(names) - set(LAYERS):
            raise KnowledgeError([f"SQL_ALLOWED_LAYERS: '{', '.join(sorted(unknown))}' is not one of {', '.join(LAYERS)}"])
        self.layers_off = set(LAYERS) - set(names)
        if GOLD in self.layers_off and not self.gold_off:
            self.switch_off_gold()

    def layer_problem(self, page: TablePage) -> str:
        """Why a table's layer cannot be used here, or an empty text."""
        if self.gold_off and page.meta.layer == GOLD:
            return f"{GOLD} tables are switched off here; use {SILVER} tables."
        if page.meta.layer in self.layers_off:
            return f"{page.meta.layer} tables are switched off here; use {' or '.join(n for n in LAYERS if n not in self.layers_off)} tables."
        return ""

    def switch_off_gold(self) -> None:
        """GOLD_REQUIRED=false: gold tables are left out (not searched, not shown, refused by the SQL guard) and the
        rules tell the SQL writers to use silver. Their pages are not changed: a table is never marked broken here."""
        self.gold_off = True
        self.rules = f"{self.rules.rstrip()}\n\n{SILVER_ONLY_RULE}"

    # ------------------------------------------------------------ validation

    def validate(self) -> tuple[list[str], list[str]]:
        errors: list[str] = []
        warnings: list[str] = []
        for tid, page in self.tables.items():
            m = page.meta
            if m.layer not in LAYERS:
                errors.append(f"{tid}: layer '{m.layer}' is not in pack.yaml ({', '.join(LAYERS)})")
            if m.domain is None:
                warnings.append(f"{tid}: no domain (excluded from search until set)")
            elif self.domains and m.domain not in self.domains:
                errors.append(f"{tid}: domain '{m.domain}' is not in the access file ({', '.join(self.domains)})")
            for target in m.superseded_by:
                if target not in self.tables:
                    errors.append(f"{tid}: superseded_by '{target}' has no page")
            if m.status == "broken":
                continue
            if not page.columns:
                errors.append(f"{tid}: no columns table")
                continue
            if not m.purpose or not m.grain:
                (errors if m.reviewed is True else warnings).append(f"{tid}: purpose and grain are required")
            refs = {"primary_key": m.primary_key, "period_columns": m.period_columns, "pii_columns": m.pii_columns,
                    "no_sum_columns": m.no_sum_columns, "totals_need": m.totals_need}
            if m.entity_column:
                refs["entity_column"] = [m.entity_column]
            for field, cols in refs.items():
                if field in m.proposed_fields:
                    continue
                for c in cols:
                    if not page.has_column(c):
                        errors.append(f"{tid}: {field} column '{c}' is not in the columns table")
            names = [c.name for c in page.columns]
            if len(names) != len(set(names)):
                errors.append(f"{tid}: duplicate column names")

        seen: set[str] = set()
        for j in self.joins:
            if j.id in seen:
                errors.append(f"joins.yaml: duplicate id {j.id}")
            seen.add(j.id)
            for side, tid, idx in (("from", j.from_, 0), ("to", j.to, 1)):
                page = self.tables.get(tid)
                if page is None:
                    errors.append(f"joins.yaml {j.id}: {side} table '{tid}' has no page")
                    continue
                for pair in j.keys:
                    if not page.has_column(pair[idx]):
                        errors.append(f"joins.yaml {j.id}: column '{pair[idx]}' is not in {tid}")

        for e in self.examples:
            listed = set()
            for t in e.tables:
                page = self.tables.get(t)
                if page is None:
                    errors.append(f"examples.yaml {e.id}: table '{t}' has no page")
                else:
                    listed.add(page.meta.fqn.lower())
            try:
                used = sql_tables(e.sql)
            except sqlglot.errors.ParseError as exc:
                errors.append(f"examples.yaml {e.id}: SQL does not parse: {str(exc)[:200]}")
                continue
            if used != listed:
                errors.append(f"examples.yaml {e.id}: SQL reads {sorted(used)} but tables lists {sorted(listed)}")

        for g in self.glossary:
            for t in g.tables:
                if t not in self.tables:
                    errors.append(f"glossary.md '{g.term}': table '{t}' has no page")
        errors += concept_map.validate(self.concepts, self)
        defined: dict[str, str] = {}
        for g in self.glossary:
            key = " ".join(_words(g.term))
            if key in defined:
                errors.append(f"'{g.term}' is defined twice ({defined[key]} and {g.concept or 'glossary.md'}): keep one")
            defined[key] = g.concept or "glossary.md"
        for domain in self.domain_notes:
            if self.domains and domain not in self.domains:
                errors.append(f"domains/{domain}.md: '{domain}' is not a domain in the access file")
        return errors, warnings

    # ------------------------------------------------------------ lookup

    def resolve_table(self, name: str) -> TablePage | None:
        tid = self._by_name.get(name.strip().strip("`").lower())
        return self.tables.get(tid) if tid else None

    def searchable(self, domains: list[str] | None = None) -> set[str]:
        """Active tables with a domain, limited to `domains` (None or '*' = all)."""
        allow_all = domains is None or "*" in domains
        return {
            tid
            for tid, p in self.tables.items()
            if p.meta.status == "active" and p.meta.domain and not p.meta.superseded_by
            and not self.layer_problem(p)
            and (allow_all or p.meta.domain in domains)  # type: ignore[operator]
        }

    def search_tables(self, query: str, k: int = 5, domains: list[str] | None = None) -> list[SearchHit]:
        """Best tables for the words, gold first within a business area: gold views carry the business logic (signs,
        statuses, hierarchies), so a gold table that matches nearly as well as a silver table of the same area
        (within GOLD_BOOST) is ranked just above it. Other areas keep their order."""
        hits = self.index.search(query, k=k * 2, allowed=self.searchable(domains))
        metas = [(tid, score, self.tables[tid].meta) for tid, score in hits]
        best_silver: dict[str | None, float] = {}
        for _, score, m in metas:
            if m.layer == SILVER:
                best_silver[m.domain] = max(best_silver.get(m.domain, 0.0), score)
        out = []
        for tid, score, m in metas:
            top = best_silver.get(m.domain)
            key = top + 1e-6 if m.layer == GOLD and top is not None and score < top <= score * GOLD_BOOST else score
            out.append((key, SearchHit(table=tid, fqn=m.fqn, score=round(score, 3), domain=m.domain, layer=m.layer,
                                       purpose=m.purpose)))
        out.sort(key=lambda kh: -kh[0])  # stable: equal scores keep the search order
        return [h for _, h in out[:k]]

    def join_path(self, a: str, b: str) -> list[Join] | None:
        """Shortest chain of approved joins between two tables (either direction); None if not connected."""
        pa, pb = self.resolve_table(a), self.resolve_table(b)
        if pa is None or pb is None:
            return None
        start, goal = pa.id, pb.id
        if start == goal:
            return []
        approved = [j for j in self.joins if j.status == "approved"]
        prev: dict[str, tuple[str, Join]] = {}
        queue, seen = deque([start]), {start}
        while queue:
            node = queue.popleft()
            for j in approved:
                if node not in (j.from_, j.to):
                    continue
                nxt = j.other(node)
                if nxt in seen:
                    continue
                seen.add(nxt)
                prev[nxt] = (node, j)
                if nxt == goal:
                    path, cur = [], goal
                    while cur != start:
                        cur, join = prev[cur]
                        path.append(join)
                    return list(reversed(path))
                queue.append(nxt)
        return None

    def glossary_lookup(self, text: str, domains: list[str] | None = None) -> list[GlossaryEntry]:
        """Entries whose term or alias is used in `text`.

        Singular and plural are the same, and the words of a longer name may come in any order with up to two other words
        among them ("reconciliations are open" uses "open reconciliation"). A match is dropped when a longer name covers
        the same words. `domains` keeps only entries with a table in those business areas (entries without tables always
        count). Longer matches come first.
        """
        return [g for _, g in self._glossary_matches(text, domains)]

    def _glossary_matches(self, text: str, domains: list[str] | None = None) -> list[tuple[int, GlossaryEntry]]:
        """(number of words matched, entry), longest first; shorter matches on the same words dropped."""
        words = _words(text)
        found: list[tuple[set[int], int, GlossaryEntry]] = []
        for order, g in enumerate(self.glossary):
            if domains is not None and g.tables and not any(
                    self.tables[t].meta.domain in domains for t in g.tables if t in self.tables):
                continue
            best: set[int] = set()
            for name in g.names:
                at = _find_name(words, _words(name))
                if len(at) > len(best):
                    best = at
            if best:
                found.append((best, order, g))
        kept = [m for m in found if not any(len(o[0]) > len(m[0]) and m[0] <= o[0] for o in found)]
        return [(len(at), g) for at, _, g in sorted(kept, key=lambda m: (-len(m[0]), _gap(m[0]), m[1]))]

    # ------------------------------------------------------------ business areas

    @property
    def fast_tables(self) -> int:
        """How many tables the fast path gets: more without gold, because one gold table is built from several silver ones."""
        return FAST_TABLES_SILVER if self.gold_off else FAST_TABLES

    def _named_tables(self, text: str, allowed: list[str] | None, ok: set[str]) -> list[str]:
        """Tables of the business concepts and definitions of two words or more that the question uses."""
        # only things that can be asked about: a lookup table ("legal entity") must not pull its area in
        concepts = [t for n, c, _ in self.match_concepts(text, allowed) if n > 1 and self._askable(c)
                    for t in self.concept_tables(c, ok)]
        # a term pulls its table in only when a concept of the same business area is not already named
        terms = [g.tables[0] for n, g in self._glossary_matches(text)
                 if n > 1 and g.tables and g.tables[0] in ok and (not g.concept or self.tables[g.tables[0]].meta.type != "dim")]
        return list(dict.fromkeys(concepts + terms))

    def candidate_tables(self, text: str, allowed: list[str] | None = None, k: int = 5) -> list[str]:
        """Tables for a question: first those named by a definition or a business concept of two words or more that the
        question uses (such a term is more specific than single word overlap), then the search results. When the question
        names its concept, the search only adds tables of the same business areas: a table of another area that shares a
        word would only mislead. Only tables in `allowed` areas."""
        named = self._named_tables(text, allowed, self.searchable(allowed))
        areas = {self.tables[t].meta.domain for t in named}
        searched = [h.table for h in self.search_tables(text, k=k * 3 if areas else k, domains=allowed)
                    if not areas or h.domain in areas]
        # without gold, a concept stands for all the silver tables its gold table is built from
        return list(dict.fromkeys(named[:k if self.gold_off else 2] + searched))[:k]

    def unjoined_tables(self, text: str, tables: list[str], allowed: list[str] | None = None) -> list[str]:
        """Without gold: the tables behind the question's main concept that no approved join connects to its first one, so one
        query cannot rebuild what the gold table held. Lookup (dim) tables do not count. Empty = nothing stands in the way."""
        if not self.gold_off:
            return []
        ok = self.searchable(allowed)
        main = next((c for n, c, _ in self.match_concepts(text, allowed) if n > 1 and self._askable(c)), None)
        if main is None or not (main.table or "").startswith(f"{GOLD}."):
            return []
        needed = [t for t in self.concept_tables(main, ok) if t in tables
                  and self.tables[t].meta.type != "dim" and not self.tables[t].meta.name.startswith("dim_")]
        return [t for t in needed[1:] if not self.join_path(needed[0], t)]

    def sure_tables(self, text: str, allowed: list[str] | None = None) -> list[str]:
        """The tables of a question that names its data beyond doubt: business concepts of two words or more, all of one business
        area, on tables that approved joins connect. Empty when there is any doubt."""
        ok = self.searchable(allowed)
        named = [c for n, c, _ in self.match_concepts(text, allowed) if n > 1 and self._askable(c)]
        if not named or len({c.domain for c in named}) > 1:
            return []
        per_concept = [self.concept_tables(c, ok) for c in named]
        tables = list(dict.fromkeys(t for found in per_concept for t in found))
        if not all(per_concept) or self.unjoined_tables(text, tables, allowed):
            return []
        if any(self.join_path(tables[0], t) is None for t in tables[1:]):
            return []
        search = self.search_tables(text, k=1, domains=allowed)  # the words must not point to another area
        return tables if not search or search[0].domain == named[0].domain else []

    def silver_sources(self, table_id: str) -> list[str]:
        """The silver tables a gold table is built from (its page's `built_from`), as table ids."""
        page = self.tables.get(table_id)
        if page is None:
            return []
        names = page.meta.silver_fallback or page.meta.built_from
        found = [self.resolve_table(f"{SILVER}.{name.split('.')[-1]}") for name in names]
        return list(dict.fromkeys(p.id for p in found if p is not None))

    def concept_tables(self, concept: concept_map.Concept, ok: set[str]) -> list[str]:
        """Where a concept's data is read: its own table, or with gold switched off the silver tables its gold table is
        built from (gold is made from silver, so silver holds the same facts)."""
        if concept.table is None:
            return []
        if concept.table in ok:
            return [concept.table]
        if self.gold_off and concept.table.startswith(f"{GOLD}."):
            return [t for t in self.silver_sources(concept.table) if t in ok][:FAST_TABLES_SILVER]
        return []

    def _askable(self, concept: concept_map.Concept) -> bool:
        return bool(concept.states or concept.measures) or self.tables[concept.table].meta.type != "dim"

    # ------------------------------------------------------------ concepts

    def match_concepts(self, text: str, allowed: list[str] | None = None) -> list[tuple[int, concept_map.Concept, set[str]]]:
        """(words matched, concept, names of its states / measures / fields used), best match first."""
        words = _words(text)
        allow_all = allowed is None or "*" in allowed
        found = []
        for order, c in enumerate(self.concepts):
            if not allow_all and c.domain not in allowed:  # type: ignore[operator]
                continue
            asked: set[str] = set()
            best: set[int] = set()
            for names, term in [(c.names, None), *((t.names, t) for t in c.terms)]:
                for at in (_find_name(words, _words(n)) for n in names):
                    if not at:
                        continue
                    if term is not None:
                        asked.add(term.name)
                    if (len(at), -_gap(at)) > (len(best), -_gap(best) if best else 0):
                        best = at
            if best:
                found.append((-len(best), _gap(best), -len(asked), order, c, asked, best))
        # "cash reconciliation" covers "reconciliation": the shorter match on the same words is dropped
        kept = [f for f in found if not any(len(o[6]) > len(f[6]) and f[6] <= o[6] for o in found)]
        return [(-f[0], f[4], f[5]) for f in sorted(kept, key=lambda f: f[:4])]

    def areas_of(self, text: str, allowed: list[str] | None, tables: list[str]) -> list[str]:
        """The business areas of a question: that of its first candidate table, then those of the concepts it names with
        two words or more. At most two."""
        found = [self.tables[tables[0]].meta.domain] if tables else []
        found += [c.domain for n, c, _ in self.match_concepts(text, allowed) if n > 1 and self._askable(c)]
        return [d for d in dict.fromkeys(found) if d][:2]

    def concepts_for(self, text: str, allowed: list[str] | None, tables: list[str],
                     limit: int = 3) -> list[tuple[concept_map.Concept, set[str]]]:
        """The concepts to show for a question: those held in its first candidate tables (the ones it names first), then
        those whose words it uses, within the business areas of the question."""
        areas = set(self.areas_of(text, allowed, tables))
        ok = self.searchable(allowed)
        # a concept whose table cannot be used (broken, superseded, outside the role) is never shown: the model would query it
        matched = {c.id: (c, asked) for _, c, asked in self.match_concepts(text, allowed)
                   if c.domain in areas and (c.table is None or self.concept_tables(c, ok))}
        named = set(self._named_tables(text, allowed, ok))
        lead = [t for t in tables[:2] if not named or t in named]  # a table the search added brings no concept of its own
        held = [c for t in lead for c in self.concepts if c.table == t and t in ok and c.domain in areas]
        held.sort(key=lambda c: (tables.index(c.table), c.id not in matched))
        ordered = [c.id for c in held] + list(matched)
        by_id = {c.id: c for c in self.concepts}
        return [matched.get(i, (by_id[i], set())) for i in list(dict.fromkeys(ordered))[:limit]]

    def concept_context(self, chosen: list[tuple[concept_map.Concept, set[str]]]) -> str:
        return "\n\n".join(concept_map.render(c, self, asked) for c, asked in chosen)

    def domains_for(self, text: str, allowed: list[str] | None = None) -> list[str]:
        """The business areas a task is about. Only areas in `allowed` (None or '*' = all)."""
        return self.areas_of(text, allowed, self.candidate_tables(text, allowed))

    def notes_for(self, domains: list[str]) -> str:
        return "\n\n".join(self.domain_notes[d] for d in dict.fromkeys(domains) if d in self.domain_notes)

    def similar_examples(self, question: str, k: int = 3, domains: list[str] | None = None) -> list[Example]:
        allowed = None
        if domains is not None and "*" not in domains:
            ok = self.searchable(domains)
            allowed = {e.id for e in self.examples if all(t in ok for t in e.tables)}
        elif self.gold_off or self.layers_off:  # an example the SQL guard would refuse only misleads
            allowed = {e.id for e in self.examples if not any(self.layer_problem(self.tables[t]) for t in e.tables if t in self.tables)}
        by_id = {e.id: e for e in self.examples}
        if self.example_match is None:
            return [by_id[i] for i, _ in self.example_index.search(question, k=k, allowed=allowed)]
        least, enough = self.example_match
        near = [(self.example_fit(question, e.question), n, e) for n, e in enumerate(
            by_id[i] for i, _ in self.example_index.search(question, k=max(k * 5, 15), allowed=allowed))]
        fit = sorted((f for f in near if f[0] >= least), key=lambda f: (-f[0], f[1]))
        close = [f for f in fit if f[0] >= enough]  # can be several: the same words can ask for a count or for one item
        return [e for _, _, e in (close or fit)[:k]]

    @cached_property
    def _business_words(self) -> set[str]:
        return set(self.index.idf) | {w for g in self.glossary for n in g.names for w in tokenize(n)}

    def example_fit(self, question: str, example: str) -> float:
        """How much two questions share, 0 to 1, by their business words only: names, places and months say nothing about which
        query fits. A word that few examples use weighs more."""
        a, b = (set(tokenize(t)) & self._business_words for t in (question, example))
        idf = self.example_index.idf
        rare = max(idf.values(), default=1.0)
        weight = {w: idf.get(w, rare) for w in a | b}
        total = sum(weight[w] for w in a) + sum(weight[w] for w in b)
        return 2 * sum(weight[w] for w in a & b) / total if total else 0.0

    # ------------------------------------------------------------ index

    def _table_tokens(self, page: TablePage) -> list[str]:
        m = page.meta
        toks = tokenize(m.name) * 3
        for s in m.synonyms:
            toks += tokenize(s) * 2
        toks += tokenize(m.purpose)
        for c in page.columns:
            toks += tokenize(c.name)
            for s in c.synonyms:
                toks += tokenize(s)
        if m.domain and m.domain in self.domains:
            toks += tokenize(self.domains[m.domain])
        return toks

    def index_markdown(self) -> str:
        lines = [
            "# Table index",
            "",
            "Generated from the table pages by the knowledge loader (`--write-index`). Do not edit by hand.",
            "",
            "| Table | Domain | Layer | Type | Status | Grain | Purpose |",
            "|---|---|---|---|---|---|---|",
        ]
        for tid in sorted(self.tables):
            m = self.tables[tid].meta
            purpose = " ".join(m.purpose.split())
            status = f"superseded by {', '.join(m.superseded_by)}" if m.superseded_by else m.status
            lines.append(
                f"| `{tid}` | {m.domain or '-'} | {m.layer} | {m.type} | {status} | {' '.join(m.grain.split())} | {purpose} |"
            )
        return "\n".join(lines) + "\n"


@lru_cache(maxsize=1)
def get_knowledge() -> Knowledge:
    return Knowledge.load()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(KNOWLEDGE_DIR))
    ap.add_argument("--write-index", action="store_true")
    args = ap.parse_args()
    kb = Knowledge.load(args.root, catalog=CATALOG_TOKEN)  # generated files keep the token
    print(f"tables: {len(kb.tables)}, joins: {len(kb.joins)}, concepts: {len(kb.concepts)}, glossary: {len(kb.glossary)}, "
          f"examples: {len(kb.examples)}")
    for w in kb.warnings:
        print(f"warning: {w}")
    if args.write_index:
        (Path(args.root) / "INDEX.md").write_text(kb.index_markdown(), encoding="utf-8")
        (Path(args.root) / "CONCEPTS.md").write_text(concept_map.markdown(kb.concepts), encoding="utf-8")
        print("INDEX.md and CONCEPTS.md written")


if __name__ == "__main__":
    main()
