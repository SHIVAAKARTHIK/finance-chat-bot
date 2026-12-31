"""SQL guardrails, applied in code before anything reaches Databricks (SPEC section 4).

Order: one read-only SELECT/WITH statement -> every table fully qualified and in the catalog (and not broken)
-> every table in a domain the role allows -> columns that must not be summed and joins that drop rows (declared on the
table pages) -> personal-data checks -> LIMIT added / capped.
Each refusal is a plain message the agent can act on.
"""
from __future__ import annotations

import difflib
import logging
import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.lineage import lineage
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import Scope, traverse_scope

from ..access.rbac import UserAccess
from ..knowledge.loader import Knowledge
from ..knowledge.models import TablePage
from .source_rules import Unreadable, apply_source_rules

DIALECT = "databricks"

_FORBIDDEN = tuple(
    getattr(exp, n)
    for n in (
        "Insert", "Update", "Delete", "Drop", "Create", "Alter", "Merge", "Command", "Grant", "Revoke",
        "TruncateTable", "Use", "Set", "Copy", "Into", "Transaction", "Commit", "Rollback", "Cache", "Uncache",
        "Refresh", "LoadData", "Pragma", "Describe", "Show",
    )
    if hasattr(exp, n)
)


class GuardError(Exception):
    """Refusal with a fixable message."""


class PiiRefusal(GuardError):
    """Refused because the query would filter, group, sort or join by personal data, or reads it uncheckably."""


@dataclass
class GuardedQuery:
    sql: str  # what will run (LIMIT applied)
    tables: list[TablePage]
    masked_columns: set[str] = field(default_factory=set)  # output column names (lowercase) to mask
    limit_added: bool = False
    notes: list[str] = field(default_factory=list)  # shown with the result
    skipped: list[str] = field(default_factory=list)  # checks that are on but could not read this query


def _table_name(t: exp.Table) -> str:
    return ".".join(p for p in (t.catalog, t.db, t.name) if p).lower()


def _suggest(kb: Knowledge, name: str) -> str:
    short = name.split(".")[-1].lower()
    names = {p.meta.name.lower(): p.meta.fqn for p in kb.tables.values() if p.meta.status == "active"}
    close = difflib.get_close_matches(short, list(names), n=3, cutoff=0.6)
    return f" Did you mean {', '.join(names[c] for c in close)}?" if close else " Use search_tables to find the right table."


# Statements that are never a read-only query. They are refused by their first word, before parsing, so the parser
# never has to guess at them (sqlglot logs "contains unsupported syntax ... parsing as a 'Command'" for SHOW and similar).
_NOT_A_QUERY = frozenset(
    "show describe desc explain use set optimize vacuum analyze refresh cache uncache call list put get grant revoke insert "
    "update delete merge create drop alter truncate copy load pragma replace comment msck reset add remove".split()
)
_LEADING = re.compile(r"\A(?:\s|\(|--[^\n]*(?:\n|\Z)|/\*.*?\*/)*", re.S)
_WORD = re.compile(r"[A-Za-z_]+")


def _first_word(sql: str) -> str:
    rest = sql[_LEADING.match(sql).end():]
    m = _WORD.match(rest)
    return m.group(0).lower() if m else ""


class _QuietCommandFallback(logging.Filter):
    """The guard refuses every statement the parser can only read as a generic 'Command', so sqlglot's warning about it
    adds nothing to the log."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "Falling back to parsing as a 'Command'" not in record.getMessage()


_sqlglot_log = logging.getLogger("sqlglot")
if not any(isinstance(f, _QuietCommandFallback) for f in _sqlglot_log.filters):
    _sqlglot_log.addFilter(_QuietCommandFallback())


def parse_single_select(sql: str) -> exp.Query:
    word = _first_word(sql)
    if word in _NOT_A_QUERY:
        hint = (" To find tables or columns use search_tables and describe_table, not SHOW or DESCRIBE."
                if word in ("show", "describe", "desc", "list") else "")
        raise GuardError(f"Only read-only SELECT queries (optionally WITH ... SELECT) on catalog tables are allowed; "
                         f"{word.upper()} is not permitted.{hint}")
    try:
        statements = [s for s in sqlglot.parse(sql, read=DIALECT) if s is not None]
    except sqlglot.errors.ParseError as exc:
        raise GuardError(f"The SQL does not parse: {str(exc).splitlines()[0][:300]}") from exc
    if len(statements) != 1:
        raise GuardError(f"Send exactly one SQL statement (got {len(statements)}).")
    root = statements[0]
    if not isinstance(root, exp.Query):
        raise GuardError(f"Only read-only SELECT queries (optionally WITH ... SELECT) are allowed; got {root.key.upper()}.")
    for node in root.walk():
        if isinstance(node, _FORBIDDEN):
            raise GuardError(f"Only read-only SELECT queries are allowed; {node.key.upper()} is not permitted.")
    return root


def check_tables(root: exp.Query, kb: Knowledge) -> list[TablePage]:
    ctes = {c.alias_or_name.lower() for c in root.find_all(exp.CTE)}
    problems: list[str] = []
    pages: dict[str, TablePage] = {}
    for t in root.find_all(exp.Table):
        if not isinstance(t.this, exp.Identifier):
            problems.append("Table functions (for example read_files) are not allowed; query catalog tables only.")
            continue
        name = _table_name(t)
        if not t.db and t.name.lower() in ctes:
            continue
        page = kb.resolve_table(name)
        if not (t.catalog and t.db):
            if page is not None:
                problems.append(f"Use the fully qualified name {page.meta.fqn} instead of '{name}'.")
            else:
                problems.append(f"Table '{name}' is not in the catalog.{_suggest(kb, name)}")
            continue
        if page is None or page.meta.fqn.lower() != name:
            problems.append(f"Table {name} is not in the catalog.{_suggest(kb, name)}")
            continue
        if page.meta.superseded_by:
            targets = ", ".join(kb.tables[t].meta.fqn for t in page.meta.superseded_by if t in kb.tables)
            issue = next((i for i in page.meta.known_issues if i.code == "unreliable"), None)
            if issue is not None:
                problems.append(f"Table {page.meta.fqn} is not reliable: {issue.note} Query {targets} instead and say why.")
            else:
                problems.append(f"Table {page.meta.fqn} is a copy; the source of truth is {targets}. Query that instead.")
            continue
        if problem := kb.layer_problem(page):
            problems.append(f"Table {page.meta.fqn} cannot be used: {problem}")
            continue
        if page.meta.status == "broken":
            problems.append(f"Table {page.meta.fqn} cannot be queried right now (it is marked broken: {page.meta.broken_error or 'see REVIEW.md'}).")
            continue
        pages[page.id] = page
    if problems:
        raise GuardError(" ".join(dict.fromkeys(problems)))
    if not pages:
        raise GuardError("The query must read at least one catalog table.")
    return list(pages.values())


def _output_names(source: Scope) -> set[str] | None:
    """The columns a subquery or CTE gives, or None when that cannot be told (SELECT *)."""
    query = source.expression
    if not isinstance(query, exp.Query) or query.is_star:
        return None
    cte = query.find_ancestor(exp.CTE, exp.Subquery)
    renamed = cte.args.get("alias") if cte is not None else None
    if isinstance(renamed, exp.TableAlias) and renamed.columns:
        return {c.name.lower() for c in renamed.columns}
    return {n.lower() for n in query.named_selects}


def check_columns(root: exp.Query, pages: list[TablePage]) -> bool:
    """Refuse a column that its table does not have. Anything that cannot be decided from the table pages is let through:
    the database reports it. False when the query could not be read."""
    try:
        problems = _unknown_columns(root, {p.meta.fqn.lower(): p for p in pages if p.columns})
    except Exception:  # a form of SQL the scope analysis cannot read
        return False
    if problems:
        raise GuardError(" ".join(dict.fromkeys(problems)) + " Use describe_table to see the columns.")
    return True


def _unknown_columns(root: exp.Query, by_name: dict[str, TablePage]) -> list[str]:
    problems: list[str] = []
    for scope in traverse_scope(root):
        if any(True for _ in scope.find_all(exp.Lateral, exp.Unnest, exp.Pivot)):
            continue  # they add columns of their own
        known: dict[str, tuple[TablePage | None, set[str] | None]] = {}  # alias -> (its page, its columns; None = unknown)
        level: Scope | None = scope
        while level is not None:  # a subquery may also use the columns of the query around it
            for alias, (_, source) in level.selected_sources.items():
                if alias.lower() in known:
                    continue
                if isinstance(source, exp.Table):
                    page = by_name.get(_table_name(source))
                    known[alias.lower()] = (page, {c.name.lower() for c in page.columns} if page else None)
                else:
                    known[alias.lower()] = (None, _output_names(source) if isinstance(source, Scope) else None)
            level = level.parent
        if not known:
            continue
        own_aliases = {e.alias.lower() for s in scope.find_all(exp.Select) for e in s.expressions if e.alias}
        for col in scope.columns:
            name, table = col.name.lower(), col.table.lower()
            if col.parent_select is not scope.expression:  # of a subquery, which is a scope of its own
                continue
            if isinstance(col.this, exp.Star) or name.startswith("_metadata"):
                continue
            if table:
                page, columns = known.get(table, (None, None))  # an unknown prefix can be a struct column
                if columns is None or name in columns:
                    continue
                options, where = columns, page.meta.fqn if page else col.table
            else:
                if name in own_aliases or any(c is None or name in c for _, c in known.values()):
                    continue
                options = set().union(*(c for _, c in known.values() if c))
                where = ", ".join(p.meta.fqn if p else a for a, (p, _) in known.items())
            close = difflib.get_close_matches(name, sorted(options), n=3, cutoff=0.6)
            hint = f" Did you mean {', '.join(c.upper() for c in close)}?" if close else ""
            problems.append(f"Column {col.name.upper()} does not exist on {where}.{hint}")
    return problems


_TEXT = {exp.Trim: str.strip, exp.Lower: str.lower, exp.Upper: str.upper}


def _unwrap(node: exp.Expression) -> tuple[exp.Expression, list]:
    """The column or text inside trim(), lower(), upper() and brackets, with the functions in the order they are applied."""
    applied: list = []
    while True:
        change = _TEXT.get(type(node))
        if change is None and not isinstance(node, exp.Paren):
            return node, applied[::-1]
        if isinstance(node, exp.Trim) and (node.expression or node.args.get("position")):
            return node, []  # trims something else than spaces, or one side only
        if change is not None:
            applied.append(change)
        node = node.this


def _apply(value: str, changes: list) -> str:
    for change in changes:
        value = change(value)
    return value


def unknown_values(sql: str, kb: Knowledge) -> list[tuple[str, str, str, list[str]]]:
    """(table, column, value, closest stored values) for each `column = 'value'` or IN whose value the column does not hold.
    Only columns of the value index are judged; whatever cannot be traced to a table's own column is let through."""
    try:
        scopes = traverse_scope(sqlglot.parse_one(sql, read=DIALECT))
    except Exception:  # a form of SQL the scope analysis cannot read
        return []
    out: dict[tuple[str, str, str], list[str]] = {}
    for scope in scopes:
        sources = scope.selected_sources
        for test in scope.find_all(exp.EQ, exp.In):
            if test.parent_select is not scope.expression:
                continue
            sides = [(test.this, [test.expression]), (test.expression, [test.this])] if isinstance(test, exp.EQ) else [
                (test.this, test.expressions)]
            for left, rights in sides:
                col, changes = _unwrap(left)
                if not isinstance(col, exp.Column):
                    continue
                pages = [(alias, kb.resolve_table(_table_name(src)) if isinstance(src, exp.Table) else None)
                         for alias, (_, src) in sources.items()]
                if col.table:
                    page = next((p for alias, p in pages if alias.lower() == col.table.lower()), None)
                else:  # without a prefix: only when a single table can own it
                    own = [p for _, p in pages if p is None or p.column(col.name)]
                    page = own[0] if len(own) == 1 else None
                stored = kb.values.values(page.id, col.name) if page is not None and kb.values is not None else None
                if page is None or stored is None:
                    continue
                known = {_apply(v, changes): v for v in stored}
                for right in rights:
                    lit, own_changes = _unwrap(right)
                    if not (isinstance(lit, exp.Literal) and lit.is_string):
                        continue
                    wanted = _apply(lit.name, own_changes)
                    if wanted not in known:
                        near = {v.strip().lower(): v for v in stored}
                        close = difflib.get_close_matches(wanted.strip().lower(), list(near), n=3, cutoff=0.6)
                        out[page.meta.fqn, col.name.upper(), lit.name] = [near[c] for c in close]
    return [(*k, close) for k, close in out.items()]


def check_access(pages: list[TablePage], access: UserAccess | None) -> None:
    if access is None or not access.has_access:
        raise GuardError("Access denied: your account has no data access configured. Ask an administrator for a role.")
    denied = [p for p in pages if not access.role.allows_domain(p.meta.domain)]  # type: ignore[union-attr]
    if denied:
        parts = [f"{p.meta.fqn} (domain '{p.meta.domain or 'none'}')" for p in denied]
        raise GuardError(
            "Access denied: your role does not include " + ", ".join(parts) + ". Tell the user this data is outside their access."
        )


def check_sums(root: exp.Query, pages: list[TablePage]) -> None:
    """Refuse SUM / AVG over a column its table page lists in `no_sum_columns` (the value repeats across rows)."""
    blocked = {c.lower(): p for p in pages for c in p.meta.no_sum_columns}
    if not blocked:
        return
    aliases = {t.alias_or_name.lower(): _table_name(t) for t in root.find_all(exp.Table) if t.db}
    for agg in root.find_all(exp.Sum, exp.Avg):
        for col in agg.find_all(exp.Column):
            page = blocked.get(col.name.lower())
            if page is None:
                continue
            source = aliases.get(col.table.lower())
            if source is None or source == page.meta.fqn.lower():
                raise GuardError(
                    f"Do not sum or average {col.name.upper()} of {page.meta.fqn}: the value repeats across rows, so the "
                    "total is too high. Use the source named in the table's notes."
                )


def check_totals(root: exp.Query, pages: list[TablePage]) -> None:
    """A table page can name columns (`totals_need`) that a total must filter or group by, because adding every row mixes
    different measures or counts the same amount twice."""
    if next(root.find_all(exp.Sum, exp.Avg), None) is None:
        return
    used = {c.name.lower() for c in root.find_all(exp.Column)}
    for page in pages:
        missing = [c for c in page.meta.totals_need if c.lower() not in used]
        if missing:
            raise GuardError(
                f"A total from {page.meta.fqn} must filter or group by {', '.join(missing)}: adding all rows gives a wrong "
                "figure. See the table's notes."
            )


def _uses_columns(select: exp.Select, alias: str, page: TablePage, others: set[str]) -> bool:
    """True when the query reads a column of this table somewhere other than in the join conditions that attach it."""
    attaching: set[int] = set()
    for join in select.args.get("joins") or []:
        on = join.args.get("on")
        if on is not None and any(c.table.lower() == alias for c in on.find_all(exp.Column)):
            attaching.update(id(n) for n in on.walk())
    own = {c.name.lower() for c in page.columns}
    for e in select.expressions:
        if isinstance(e, exp.Star):
            return True
    for col in select.find_all(exp.Column):
        if id(col) in attaching:
            continue
        qualifier = col.table.lower()
        if qualifier == alias or (not qualifier and col.name.lower() in own and col.name.lower() not in others):
            return True
    return False


def check_joins(root: exp.Query, pages: list[TablePage]) -> list[str]:
    """A join to a lookup table with missing rows (a `dim` page with the known issue `orphans`) can drop data.

    Refused when none of that table's columns are used, because the join then only removes rows. Otherwise allowed, with a
    note that rows without a match are not in the result.
    """
    incomplete = {p.meta.fqn.lower(): p for p in pages if p.meta.type == "dim" and p.meta.has_issue("orphans")}
    if not incomplete:
        return []
    notes: list[str] = []
    for select in root.find_all(exp.Select):
        joins = [j for j in select.args.get("joins") or [] if (j.kind or "").upper() not in ("CROSS", "SEMI", "ANTI")]
        if not joins:
            continue
        source = select.args.get("from_") or select.args.get("from")
        dropping: list[exp.Table] = []
        if source is not None and isinstance(source.this, exp.Table):
            if any((j.side or "").upper() in ("", "LEFT") for j in joins):
                dropping.append(source.this)  # starting from the lookup table keeps only rows it knows
        dropping += [j.this for j in joins if (j.side or "").upper() in ("", "RIGHT") and isinstance(j.this, exp.Table)]
        for table in dropping:
            page = incomplete.get(_table_name(table))
            if page is None:
                continue
            others = {c.name.lower() for p in pages if p is not page for c in p.columns}
            if not _uses_columns(select, table.alias_or_name.lower(), page, others):
                raise GuardError(
                    f"Remove the join to {page.meta.fqn}: none of its columns are used, and this join silently drops rows "
                    "that have no matching row in it."
                )
            notes.append(f"Rows with no matching row in {page.meta.fqn} are not in this result; say so if it matters.")
    return list(dict.fromkeys(notes))


def _schema(pages: list[TablePage]) -> dict:
    schema: dict = {}
    for p in pages:
        m = p.meta
        schema.setdefault(m.catalog, {}).setdefault(m.schema_, {})[m.name] = {c.name: "STRING" for c in p.columns}
    return schema


def _is_plain_count(col: exp.Column) -> bool:
    """COUNT(col), COUNT(DISTINCT col) or approx_count_distinct(col): only the column itself is counted. A count of
    something built from the column (a CASE, a comparison) is not plain: it could tell something about one person."""
    node = col.parent
    if isinstance(node, exp.Distinct):
        node = node.parent
    return isinstance(node, (exp.Count, exp.ApproxDistinct))


def pii_masks(root: exp.Query, pages: list[TablePage]) -> set[str]:
    """Output columns that carry personal data. Refuses filtering, grouping, sorting or joining on PII columns.
    A plain count of a PII column is a number, not personal data, so it is shown."""
    pii = {(p.meta.fqn.lower(), c.name.lower()) for p in pages for c in p.columns if c.pii}
    if not pii:
        return set()
    pii_names = {c for _, c in pii}
    uses_star = any(  # SELECT * / t.* (COUNT(*) does not count)
        isinstance(e, exp.Star) or (isinstance(e, exp.Column) and isinstance(e.this, exp.Star))
        for sel in root.find_all(exp.Select)
        for e in sel.expressions
    )
    if not uses_star and not any(c.name.lower() in pii_names for c in root.find_all(exp.Column)):
        return set()
    try:
        schema = _schema(pages)
        q = qualify(root.copy(), schema=schema, dialect=DIALECT, validate_qualify_columns=False)
        counted: list[exp.Column] = []  # directly on a table column, so the value itself goes no further
        for scope in traverse_scope(q):
            for col in scope.columns:
                src = scope.sources.get(col.table)
                if isinstance(src, exp.Table) and (_table_name(src), col.name.lower()) in pii:
                    if _is_plain_count(col):
                        counted.append(col)
                        continue
                    anc = col.find_ancestor(exp.Where, exp.Group, exp.Order, exp.Having, exp.Join, exp.Window, exp.Select)
                    if not isinstance(anc, exp.Select):
                        raise PiiRefusal(
                            f"Column {col.name.upper()} holds personal data; your role may not filter, group, sort or join "
                            "by it. Remove it from WHERE / GROUP BY / ORDER BY / JOIN, or answer by team or role instead."
                        )
        for col in counted:
            col.replace(exp.Literal.number(1))  # for tracing where personal values end up
        masked: set[str] = set()
        for name in q.named_selects:
            node = lineage(name, q, schema=schema, dialect=DIALECT)
            for n in node.walk():
                if isinstance(n.source, exp.Table):
                    col_name = n.name.split(".")[-1].strip('"`').lower()
                    if (_table_name(n.source), col_name) in pii:
                        masked.add(name.lower())
        return masked
    except GuardError:
        raise
    except Exception as exc:  # cannot prove where personal data flows: refuse rather than leak
        cols = ", ".join(sorted(n.upper() for n in pii_names))
        raise PiiRefusal(
            f"This query reads personal-data columns ({cols}) in a way that cannot be checked. "
            "Leave them out, or select them directly from the table."
        ) from exc


def apply_limit(root: exp.Query, row_limit: int) -> tuple[exp.Query, bool]:
    limit = root.args.get("limit")
    if limit is None:
        return root.limit(row_limit), True
    value = limit.expression if isinstance(limit, exp.Limit) else None
    try:
        n = int(value.name) if value is not None else None
    except (TypeError, ValueError):
        n = None
    if n is None or n > row_limit:
        return root.limit(row_limit), True
    return root, False


def guard_sql(sql: str, kb: Knowledge, access: UserAccess | None, row_limit: int, *,
              columns: bool = False, source_rules: bool = False) -> GuardedQuery:
    root = parse_single_select(sql)
    pages = check_tables(root, kb)
    check_access(pages, access)
    skipped = [] if not columns or check_columns(root, pages) else ["columns"]
    rule_notes: list[str] = []
    if source_rules and any(p.id in kb.source_rules for p in pages):
        try:
            refusals, rule_notes = apply_source_rules(root, kb)
        except Unreadable:
            skipped.append("source rules")
        else:
            if refusals:
                raise GuardError(" ".join(refusals))
    check_sums(root, pages)
    check_totals(root, pages)
    notes = [*rule_notes, *check_joins(root, pages)]
    masked = set() if access is not None and access.pii_allowed else pii_masks(root, pages)
    limited, added = apply_limit(root, row_limit)
    return GuardedQuery(sql=limited.sql(dialect=DIALECT), tables=pages, masked_columns=masked, limit_added=added,
                        notes=notes, skipped=skipped)
