"""Rules about single tables that a query must respect (SQL_SOURCE_RULES), declared in source_rules.yaml of the knowledge base.

partial_coverage: the table holds only some of the entities. A SELECT that reads it must name the entities it is about, or group by
    them; otherwise it is refused with the tables that hold all of them (mode `refuse`), or runs with a note (mode `note`).
default_filter: the rows people normally mean. A simple query that does not use the filter's columns gets the filter and a note. In a
    query with joins, subqueries or a WITH clause nothing is added: it is refused, and the agent writes the filter in the right place."""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

from ..knowledge.loader import Knowledge
from ..knowledge.models import SourceRule, TablePage

_WRAPPERS = (exp.Paren, exp.Trim, exp.Lower, exp.Upper, exp.Cast)


class Unreadable(Exception):
    """The parts of this query cannot be told apart, so the rules were not applied."""


def _bare(node: exp.Expression) -> exp.Expression:
    while isinstance(node, _WRAPPERS):
        node = node.this
    return node


def _pages(scope: Scope, kb: Knowledge) -> dict[str, TablePage | None]:
    """alias -> page of the table; None for a subquery or an unknown table."""
    return {alias.lower(): kb.resolve_table(".".join(p for p in (src.catalog, src.db, src.name) if p)) if isinstance(src, exp.Table) else None
            for alias, (_, src) in scope.selected_sources.items()}


def _belongs(col: exp.Expression, alias: str, pages: dict[str, TablePage | None]) -> bool:
    """The column is read from this table. Without a prefix: when no other table of the SELECT has a column with this name."""
    page = pages[alias]
    if not isinstance(col, exp.Column) or page is None or page.column(col.name) is None:
        return False
    if col.table:
        return col.table.lower() == alias
    return not any(p is not None and p.column(col.name) for a, p in pages.items() if a != alias)


def _names_entity(cond: exp.Expression | None, is_entity) -> bool:
    """The condition limits the entity column to values written in the query."""
    if isinstance(cond, exp.Paren):
        return _names_entity(cond.this, is_entity)
    if isinstance(cond, exp.And):
        return _names_entity(cond.this, is_entity) or _names_entity(cond.expression, is_entity)
    if isinstance(cond, exp.Or):
        return _names_entity(cond.this, is_entity) and _names_entity(cond.expression, is_entity)
    if isinstance(cond, exp.EQ):
        a, b = _bare(cond.this), _bare(cond.expression)
        return (is_entity(a) and isinstance(b, exp.Literal)) or (is_entity(b) and isinstance(a, exp.Literal))
    if isinstance(cond, exp.In):
        return is_entity(_bare(cond.this)) and bool(cond.expressions) and all(isinstance(_bare(e), exp.Literal) for e in cond.expressions)
    return False


def _narrowed(select: exp.Select, alias: str, is_entity) -> bool:
    where = select.args.get("where")
    if where is not None and _names_entity(where.this, is_entity):
        return True
    for join in select.args.get("joins") or []:
        # the condition of an outer join removes rows only from the table on its optional side
        side, attached = (join.side or "").upper(), join.this.alias_or_name.lower() == alias
        if (side == "" or (side == "LEFT" and attached) or (side == "RIGHT" and not attached)) and _names_entity(join.args.get("on"), is_entity):
            return True
    return False


def _grouped(select: exp.Select, is_entity) -> bool:
    group = select.args.get("group")
    items = select.expressions
    for e in group.expressions if group is not None else []:
        if isinstance(e, exp.Literal) and e.name.isdigit() and 1 <= int(e.name) <= len(items):  # GROUP BY 1
            e = items[int(e.name) - 1]
        elif isinstance(e, exp.Column) and not e.table:  # GROUP BY the name given in the SELECT
            e = next((i for i in items if i.alias and i.alias.lower() == e.name.lower()), e)
        if is_entity(_bare(e.this if isinstance(e, exp.Alias) else e)):
            return True
    return False


def _coverage(rule: SourceRule, select: exp.Select, alias: str, pages: dict[str, TablePage | None], kb: Knowledge) -> tuple[str, str]:
    """(refusal, note)."""
    page = pages[alias]
    entity = page.meta.entity_column if page else None
    if page is None or not entity:
        return "", ""

    def is_entity(node: exp.Expression) -> bool:
        return _belongs(node, alias, pages) and node.name.lower() == entity.lower()

    if _narrowed(select, alias, is_entity):
        return "", ""
    note = f"{page.meta.fqn} holds only some of the values of {entity}: {rule.reason} Say that this is not the complete picture."
    if rule.mode == "note" or _grouped(select, is_entity):
        return "", note
    # a table that is switched off here is no help
    other = [kb.tables[t].meta.fqn for t in rule.use_instead if t in kb.tables and not kb.layer_problem(kb.tables[t])]
    instead = f" For all of them use {' or '.join(other)}." if other else ""
    return (f"{page.meta.fqn} holds only some of the values of {entity}: {rule.reason} Filter {entity} with = or IN to the ones the "
            f"question names.{instead}"), ""


def _filter_columns(condition: str) -> set[str]:
    return {c.name.lower() for c in sqlglot.parse_one(condition, read="databricks").find_all(exp.Column)}


def apply_source_rules(root: exp.Query, kb: Knowledge) -> tuple[list[str], list[str]]:
    """(refusals, notes). A default filter is added to `root` itself."""
    try:
        scopes = traverse_scope(root)
        read = [(s, _pages(s, kb)) for s in scopes if isinstance(s.expression, exp.Select)]
    except Exception as exc:  # a form of SQL the scope analysis cannot read
        raise Unreadable from exc
    refusals: list[str] = []
    notes: list[str] = []
    for scope, pages in read:
        for alias, page in pages.items():
            for rule in kb.source_rules.get(page.id, []) if page is not None else []:
                if rule.kind == "partial_coverage":
                    refusal, note = _coverage(rule, scope.expression, alias, pages, kb)
                    refusals += [refusal] if refusal else []
                    notes += [note] if note else []
                    continue
                needed = _filter_columns(rule.condition)
                if any(c.name.lower() in needed and _belongs(c, alias, pages) for c in scope.columns):
                    continue  # the query decides about these rows itself
                assert page is not None
                named = ", ".join(sorted(c.upper() for c in needed))
                simple = len(scopes) == 1 and len(pages) == 1 and root is scope.expression and not scope.expression.args.get("laterals")
                if not simple:
                    refusals.append(f"{page.meta.fqn} needs the filter {rule.condition} ({rule.reason}) Add it in the SELECT that reads the "
                                    f"table. If the question asks for other rows, filter or group by {named} there instead.")
                    continue
                node = next(iter(scope.selected_sources.values()))[0]
                condition = sqlglot.parse_one(rule.condition, read="databricks")
                for col in condition.find_all(exp.Column):
                    col.set("table", exp.to_identifier(node.alias) if node.alias else None)
                scope.expression.where(condition, copy=False)
                notes.append(f"Filter added: {rule.condition} on {page.meta.fqn} ({rule.reason}) Say so in the answer. For other rows, "
                             f"filter or group by {named}.")
    return list(dict.fromkeys(refusals)), list(dict.fromkeys(notes))
