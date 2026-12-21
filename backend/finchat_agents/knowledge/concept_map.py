"""The concepts layer: business concepts, how they relate, and what their words mean in the data.

One YAML file per business area in `knowledge_base/concepts/`. A concept is a thing the business talks about (a
reconciliation, a fixed asset). It says which table holds it, which words name it, which states it can be in (as SQL
conditions), what can be measured on it (as SQL aggregates), which columns answer common questions and which other
concepts it relates to (through approved joins).

It is a hint for the agents, built into their context for the concepts a question is about. It routes nothing and holds no
data values. Everything in it is checked against the table pages and joins when the knowledge layer loads.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Callable

import sqlglot
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlglot import exp

from ..pack import get_pack
from .models import GlossaryEntry

if TYPE_CHECKING:  # pragma: no cover
    from .loader import Knowledge


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Term(_Strict):
    name: str
    synonyms: list[str] = Field(default_factory=list)
    means: str

    @property
    def names(self) -> list[str]:
        return [self.name, *self.synonyms]


class State(Term):
    condition: str  # SQL condition over the concept's own columns


class Measure(Term):
    expression: str  # SQL aggregate over the concept's own columns
    within: str = ""  # what it may be added up within, e.g. "one period"


class FieldRef(Term):
    columns: list[str]  # the columns that answer it


class Relation(_Strict):
    to: str  # concept id
    means: str
    join: str = ""  # id of an approved join; empty = a business relationship without a direct join
    note: str = ""


class Concept(_Strict):
    id: str
    name: str
    domain: str
    table: str  # schema.table
    means: str
    synonyms: list[str] = Field(default_factory=list)
    relations: list[Relation] = Field(default_factory=list)
    states: list[State] = Field(default_factory=list)
    measures: list[Measure] = Field(default_factory=list)
    fields: list[FieldRef] = Field(default_factory=list)

    @property
    def names(self) -> list[str]:
        return [self.name, *self.synonyms]

    @property
    def terms(self) -> list[Term]:
        return [*self.states, *self.measures, *self.fields]


def load_concepts(folder: Path, read: Callable[[Path], str] | None = None) -> tuple[list[Concept], list[str]]:
    concepts: list[Concept] = []
    problems: list[str] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            data = yaml.safe_load(read(path) if read else path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            problems.append(f"concepts/{path.name}: {str(exc)[:200]}")
            continue
        for raw in data.get("concepts", []):
            try:
                concept = Concept.model_validate(raw)
            except ValidationError as exc:
                problems.append(f"concepts/{path.name} {raw.get('id')}: {exc}")
                continue
            if concept.domain != path.stem:
                problems.append(f"concepts/{path.name} {concept.id}: domain must be '{path.stem}' (the file name)")
            concepts.append(concept)
    return concepts, problems


def _check_sql(sql: str, columns: set[str], *, aggregate: bool) -> str:
    """'' when `sql` is a condition (or an aggregate) over these columns only; otherwise what is wrong."""
    try:
        tree = sqlglot.parse_one(f"SELECT {sql} FROM t" if aggregate else f"SELECT 1 FROM t WHERE {sql}", read="databricks")
    except sqlglot.errors.ParseError as exc:
        return f"does not parse: {str(exc).splitlines()[0][:150]}"
    part = tree.expressions[0] if aggregate else tree.args["where"].this
    if next(part.find_all(exp.Query), None) is not None:
        return "must not contain a sub-query"
    unknown = sorted({c.name for c in part.find_all(exp.Column) if c.table or c.name.upper() not in columns})
    if unknown:
        return f"uses columns that are not plain columns of the table: {', '.join(unknown)}"
    has_aggregate = next(part.find_all(exp.AggFunc), None) is not None
    if aggregate and not has_aggregate:
        return "must be an aggregate such as COUNT or SUM"
    if not aggregate and has_aggregate:
        return "must not contain an aggregate"
    return ""


def validate(concepts: list[Concept], kb: "Knowledge") -> list[str]:
    errors: list[str] = []
    by_id: dict[str, Concept] = {}
    for c in concepts:
        if c.id in by_id:
            errors.append(f"concepts: duplicate concept id '{c.id}'")
        by_id[c.id] = c
    joins = {j.id: j for j in kb.joins}
    for c in concepts:
        where = f"concept {c.id}"
        page = kb.tables.get(c.table)
        if page is None:
            errors.append(f"{where}: table '{c.table}' has no page")
            continue
        if page.meta.status == "broken":  # marked as not queryable right now: kept in the file, never shown (see concepts_for)
            continue
        if page.meta.status != "active" or page.meta.superseded_by:
            errors.append(f"{where}: table '{c.table}' cannot be queried")
        if page.meta.domain != c.domain:
            errors.append(f"{where}: table '{c.table}' belongs to '{page.meta.domain}', not '{c.domain}'")
        columns = {col.name.upper() for col in page.columns}
        no_sum = {n.upper() for n in page.meta.no_sum_columns}
        for state in c.states:
            if problem := _check_sql(state.condition, columns, aggregate=False):
                errors.append(f"{where}, state '{state.name}': condition {problem}")
        for measure in c.measures:
            if problem := _check_sql(measure.expression, columns, aggregate=True):
                errors.append(f"{where}, measure '{measure.name}': expression {problem}")
            elif any(n in measure.expression.upper() for n in no_sum):
                errors.append(f"{where}, measure '{measure.name}': uses a column that must not be summed")
        for ref in c.fields:
            missing = [n for n in ref.columns if n.upper() not in columns]
            if missing:
                errors.append(f"{where}, field '{ref.name}': no such columns: {', '.join(missing)}")
        for rel in c.relations:
            other = by_id.get(rel.to)
            if other is None:
                errors.append(f"{where}: related concept '{rel.to}' does not exist")
                continue
            if rel.join:
                join = joins.get(rel.join)
                if join is None or join.status != "approved":
                    errors.append(f"{where}: join '{rel.join}' is not an approved join")
                elif {join.from_, join.to} != {c.table, other.table}:
                    errors.append(f"{where}: join '{rel.join}' does not connect {c.table} and {other.table}")
    return errors


def glossary_entries(concepts: list[Concept]) -> list[GlossaryEntry]:
    """Every state, measure and field as a glossary term, so one definition serves both."""
    out = []
    for c in concepts:
        for term in c.terms:
            if isinstance(term, State):
                how = f"Condition: `{term.condition}`."
            elif isinstance(term, Measure):
                how = f"Calculation: `{term.expression}`" + (f", within {term.within}." if term.within else ".")
            else:
                how = f"Columns: {', '.join(term.columns)}."
            out.append(GlossaryEntry(term=term.name, aliases=term.synonyms, tables=[c.table], concept=c.id,
                                     text=f"{term.means} {how}"))
    return out


def render(concept: Concept, kb: "Knowledge", asked: set[str] | None = None) -> str:
    """The concept as the agents read it."""
    asked = asked or set()
    page = kb.tables[concept.table]
    mark = lambda t: " (asked about)" if t.name in asked else ""  # noqa: E731
    lines = [f"### {concept.name}: {page.meta.fqn}", concept.means]
    gold_off = getattr(kb, "gold_off", False)
    gold, silver = get_pack().layers.business, get_pack().layers.detail
    if gold_off and page.meta.layer == gold:
        sources = [kb.tables[t].meta.fqn for t in kb.silver_sources(concept.table) if t in kb.searchable()]
        lines = [f"### {concept.name}: {gold} tables are switched off; build it from the {silver} tables "
                 f"{', '.join(sources)}", concept.means,
                 "The conditions and calculations below are the business definition, written on the "
                 f"{gold} view's columns. Apply the same logic to the {silver} tables (check their columns with "
                 f"describe_table) and never query the {gold} view."]
        page = None  # grain and company column below belong to the gold view
    if page is not None and page.meta.grain:
        lines.append(f"Grain: {page.meta.grain}.")
    if page is not None and page.meta.entity_column:
        lines.append(f"{get_pack().entity.one.capitalize()} column: {page.meta.entity_column}.")
    if concept.states:
        lines.append("States (use these conditions):")
        lines += [f"- {s.name}{mark(s)}: {s.means} Condition: {s.condition}" for s in concept.states]
    if concept.measures:
        lines.append("Measures:")
        lines += [f"- {m.name}{mark(m)}: {m.means} Calculation: {m.expression}"
                  + (f" (add up only within {m.within})" if m.within else "") for m in concept.measures]
    if concept.fields:
        lines.append("Fields:")
        lines += [f"- {f.name}{mark(f)}: {', '.join(f.columns)}. {f.means}" for f in concept.fields]
    if concept.relations:
        joins = {j.id: j for j in kb.joins}
        by_id = {c.id: c for c in kb.concepts}
        lines.append("Related:")
        for rel in concept.relations:
            other = by_id[rel.to]
            target = kb.tables[other.table]
            if gold_off and target.meta.layer == gold:  # never point at a gold table: name what it is built from
                built = ", ".join(kb.tables[t].meta.fqn for t in kb.silver_sources(other.table)) or f"its {silver} sources"
                lines.append(f"- {rel.means} ({other.name}: built from {built}).")
                continue
            line = f"- {rel.means} ({other.name}: {target.meta.fqn})"
            if rel.join:
                j = joins[rel.join]
                line += " ON " + j.condition(kb.tables[j.from_].meta.name, kb.tables[j.to].meta.name)
            lines.append(line + (f". {rel.note}" if rel.note else "."))
    return "\n".join(lines)


def markdown(concepts: list[Concept]) -> str:
    """A readable map of the concepts (knowledge_base/CONCEPTS.md)."""
    by_id = {c.id: c for c in concepts}
    node = lambda c: c.id.replace("-", "_")  # noqa: E731
    lines = ["# Concept map", "",
             "Generated from `knowledge_base/concepts/` by `python -m finchat_agents.knowledge.loader --write-index`. Do not edit "
             "by hand.", ""]
    for domain in dict.fromkeys(c.domain for c in concepts):
        own = [c for c in concepts if c.domain == domain]
        lines += [f"## {domain}", "", "```mermaid", "flowchart LR"]
        lines += [f'  {node(c)}["{c.name}"]' for c in own]
        for c in own:
            lines += [f'  {node(c)} -->|"{r.means}"| {node(by_id[r.to])}' for r in c.relations]
        lines += ["```", ""]
        for c in own:
            lines += [f"### {c.name}", "", c.means, "", f"Held in `{c.table}`."]
            if c.synonyms:
                lines.append(f"Also called: {', '.join(c.synonyms)}.")
            rows = [("State", s.name, s.means, f"`{s.condition}`") for s in c.states]
            rows += [("Measure", m.name, m.means, f"`{m.expression}`" + (f" within {m.within}" if m.within else ""))
                     for m in c.measures]
            rows += [("Field", f.name, f.means, ", ".join(f"`{n}`" for n in f.columns)) for f in c.fields]
            if rows:
                lines += ["", "| Kind | Term | Meaning | In the data |", "|---|---|---|---|"]
                lines += [f"| {k} | {n} | {m} | {d.replace('|', chr(92) + '|')} |" for k, n, m, d in rows]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"
