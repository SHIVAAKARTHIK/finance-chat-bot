"""Checks on a finished analysis, in code, each behind its own switch: what is missing (TYPED_GAPS_ENABLED, GAP_CHECK_ENABLED),
results that contradict each other (DISAGREEMENT_FLAGS_ENABLED) and how far an answer can be trusted (TRUST_LABEL_ENABLED)."""
from __future__ import annotations

import copy
from decimal import Decimal
from itertools import combinations
from typing import Any, Iterable

import sqlglot
from sqlglot import exp

from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.runtime.agent import Agent
from text2sql_kit.tools.run_sql import SqlResult
from .number_refs import is_name_column, show_value
from .specialists import load_prompt
from .supervisor import GAP_KINDS, Gap

GAPS_SCHEMA = {
    "type": "array",
    "description": "Every part of the request that could not be answered from the data. Leave out when nothing is missing.",
    "items": {"type": "object", "properties": {
        "kind": {"type": "string", "enum": list(GAP_KINDS)},
        "what": {"type": "string", "description": "The missing part in a few business words."}}, "required": ["kind", "what"]},
}
GAP_TEXT = {
    "no_rows": "No data was found for {}.",
    "value_not_found": "This was not found in the data: {}.",
    "no_access": "This is outside your access: {}.",
    "not_available": "This is not part of the available data: {}.",
    "failed": "This could not be worked out: {}.",
}


def ask_for_gaps(agent: Agent) -> None:
    """Let this agent report what is missing, as a field of its result."""
    if agent.finish_tool is None:
        return
    schema = copy.deepcopy(agent.finish_tool.input_schema)
    schema["properties"]["gaps"] = GAPS_SCHEMA
    agent.finish_tool = agent.finish_tool.model_copy(update={"input_schema": schema})
    agent.system_prompt = f"{agent.system_prompt}\n\n{load_prompt('gaps')}"


def gap_caveats(gaps: list[Gap]) -> list[str]:
    return list(dict.fromkeys(GAP_TEXT[g.kind].format(g.what.strip().rstrip(".")) for g in gaps))


# ---------------------------------------------------------------------------------------------------- contradictions


def _filter_values(sql: str) -> tuple[str, ...] | None:
    """The values a query filters by. Two sources name their columns differently, so only the values are compared."""
    try:
        tree = sqlglot.parse_one(sql, read="databricks")
    except sqlglot.errors.SqlglotError:
        return None
    return tuple(sorted(lit.name.lower() for where in tree.find_all(exp.Where) for lit in where.find_all(exp.Literal)))


def _by_key(result: SqlResult) -> dict[tuple, dict[str, Decimal]] | None:
    """The figures of each row under what the row is about, or None when two rows are about the same thing."""
    numeric = {i for i, c in enumerate(result.columns) if not is_name_column(c)
               and any(r[i] is not None for r in result.rows)
               and all(r[i] is None or (isinstance(r[i], (int, float, Decimal)) and not isinstance(r[i], bool)) for r in result.rows)}
    out: dict[tuple, dict[str, Decimal]] = {}
    for row in result.rows:
        key = tuple(sorted((c.lower(), str(row[i]).strip().lower()) for i, c in enumerate(result.columns) if i not in numeric))
        if key in out:
            return None
        out[key] = {result.columns[i].lower(): Decimal(str(row[i])) for i in numeric if row[i] is not None}
    return out


def disagreements(results: Iterable[SqlResult], kb: Knowledge) -> list[str]:
    """One note for each pair of results from different sources with the same columns and filters but other figures."""

    def area(r: SqlResult) -> str:
        pages = [p for t in r.tables if (p := kb.resolve_table(t)) is not None and p.meta.domain]
        return ", ".join(dict.fromkeys(kb.domains.get(p.meta.domain or "", p.meta.domain or "") for p in pages))

    notes = []
    for a, b in combinations([r for r in results if r.row_count], 2):
        if set(a.tables) == set(b.tables) or {c.lower() for c in a.columns} != {c.lower() for c in b.columns}:
            continue
        filters = _filter_values(a.sql)
        if filters is None or filters != _filter_values(b.sql):
            continue
        left, right = _by_key(a), _by_key(b)
        if left is None or right is None:
            continue
        found = next(((key, c, x, right[key][c]) for key, row in left.items() if key in right for c, x in row.items()
                      if c in right[key] and abs(x - right[key][c]) > Decimal("0.01")), None)
        if found is None:
            continue
        key, column, x, y = found
        about = ", ".join(v for _, v in key)
        first, second = area(a), area(b)
        where = f" ({first} and {second})" if first and second and first != second else ""
        label = column.replace("_", " ") + (f", {about}" if about else "")
        notes.append(f"Two sources{where} give different figures for {label}: {show_value(x, column)} and {show_value(y, column)}. "
                     "Check which one applies.")
    return list(dict.fromkeys(notes))


# ---------------------------------------------------------------------------------------------------- trust


def query_pattern(sql: str, kb: Knowledge, row_limit: int) -> str:
    """The query without what changes from question to question: the entity and period asked for, aliases of tables, the order of
    conditions and the added row limit. Empty when it cannot be told safely."""
    try:
        tree = sqlglot.parse_one(sql, read="databricks")
    except sqlglot.errors.SqlglotError:
        return ""
    names: dict[str, str] = {}
    free: set[str] = set()
    for t in tree.find_all(exp.Table):
        page = kb.resolve_table(".".join(p for p in (t.catalog, t.db, t.name) if p)) if t.db else None
        alias = t.alias_or_name.lower()
        if alias in names:  # one name for two things: they cannot be told apart
            return ""
        names[alias] = t.name.lower()
        t.set("alias", None)
        if page is not None:
            free |= {c.lower() for c in (page.meta.entity_column, *page.meta.period_columns) if c}
    if len(set(names.values())) != len(names):
        return ""
    for ident in tree.find_all(exp.Identifier):
        ident.set("this", ident.name.lower())
        ident.set("quoted", False)
    for col in tree.find_all(exp.Column):
        if col.table:
            col.set("table", exp.to_identifier(names.get(col.table, col.table)))
    for cond in tree.find_all(exp.EQ, exp.In, exp.Between, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Like, exp.ILike):
        if any(c.name in free for c in cond.find_all(exp.Column)):
            if isinstance(cond, exp.In) and cond.expressions:
                cond.set("expressions", [exp.Literal.string("?")])
            for lit in list(cond.find_all(exp.Literal)):
                lit.replace(exp.Literal.string("?"))
    for where in tree.find_all(exp.Where):
        parts = sorted(where.this.flatten() if isinstance(where.this, exp.And) else [where.this], key=lambda e: e.sql())
        where.set("this", exp.and_(*(p.copy() for p in parts)))
    limit = tree.args.get("limit")
    if limit is None or (limit.expression is not None and limit.expression.name.isdigit() and int(limit.expression.name) >= row_limit):
        tree.set("limit", None)
        tree.set("order", None)  # without a limit the order changes nothing in the figures
    if isinstance(tree, exp.Select):
        tree.set("expressions", [e.this if isinstance(e, exp.Alias) else e for e in tree.expressions])
    return tree.sql(dialect="databricks", comments=False)


def verified_patterns(kb: Knowledge, row_limit: int) -> set[str]:
    return {p for e in kb.examples if e.verified and (p := query_pattern(e.sql, kb, row_limit))}


def trust_label(results: list[SqlResult], patterns: set[str], kb: Knowledge, row_limit: int, *, doubts: bool) -> str:
    """verified_pattern: every query is a verified example with another entity or period. checked: no doubts,
    but a query is new or a check that is on could not read it.
    unverified: the answer is partial, holds a figure that is in no result, or two results contradict each other."""
    if doubts:
        return "unverified"
    if results and patterns and not any(r.skipped_checks for r in results) and all(query_pattern(r.sql, kb, row_limit) in patterns for r in results):
        return "verified_pattern"
    return "checked"
