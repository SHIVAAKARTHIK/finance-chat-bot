"""A data question that does not say which company: ask the user before reading figures.

The router decides that no company was named. This code offers the choices, read from the data of the most likely table
(no company is listed in code or prompts), and always offers all companies. It stays silent, and the question is answered
for all companies, when there is nothing to choose or the choices cannot be read.
"""
from __future__ import annotations

import logging

from text2sql_kit.access.rbac import UserAccess
from ..pack import get_pack
from ..memory.user_memory import asks_all_entities, unnamed_entities
from text2sql_kit.tools.catalog import column_values, visible_table
from text2sql_kit.tools.deps import DataDeps
from text2sql_kit.tools.resolve import _entity_columns, _entity_table
from text2sql_kit.tracing.databricks import called_by

log = logging.getLogger(__name__)

ENTITY = get_pack().entity
TABLES_TRIED = 3
COMPANY_OPTIONS = 3  # buttons for single companies, beside "all companies"
COMPANIES_LISTED = 10


def _area_tables(deps: DataDeps, access: UserAccess, question: str) -> list[str]:
    """Tables of the question's business area only, most likely first: the area of the business concept it names, else of
    its first likely table. Companies differ between areas, so another area's list must never be offered."""
    kb = deps.kb
    likely = kb.candidate_tables(question, access.domains, k=TABLES_TRIED)
    # a lookup concept ("company") does not say which area is asked about
    concepts = [c for _, c, _ in kb.match_concepts(question, access.domains) if kb._askable(c)]
    if not (concepts or likely):
        return []
    area = concepts[0].domain if concepts else kb.tables[likely[0]].meta.domain
    ordered = [*likely, *(c.table for c in concepts), *sorted(kb.searchable(access.domains))]
    return [t for t in dict.fromkeys(ordered) if kb.tables[t].meta.domain == area]


async def companies_for(deps: DataDeps, access: UserAccess, question: str) -> list[str]:
    """The companies of the question's area, those with the most rows first. Empty when they cannot be read."""
    for table in _area_tables(deps, access, question):
        try:  # no data is read here: find a table whose company column holds readable codes
            source = _entity_table(deps, visible_table(deps, access, table))
            column = _entity_columns(source)[0]
        except Exception:  # noqa: BLE001 - this table has no usable company column
            continue
        try:
            with called_by("clarify:company_choices"):
                found = await column_values(deps, access, source.id, column, limit=500)
        except Exception as exc:  # noqa: BLE001 - never block the question
            log.info("no company choices from %s: %s", source.id, type(exc).__name__)
            return []
        values = (str(v["value"]).strip() for v in found["values"] if v["value"] is not None)
        return list(dict.fromkeys(v for v in values if v))
    return []


async def company_clarification(deps: DataDeps, access: UserAccess, message: str,
                                question: str) -> tuple[str, list[str]] | None:
    """(text to show, options) or None. Each option is a complete question the UI can send back as it is."""
    if asks_all_entities(message) or asks_all_entities(question):
        return None
    companies = await companies_for(deps, access, question)
    if len(companies) < 2:
        return None
    # a company is named after all (for example an option the user has just chosen): do not ask again
    if any(len(unnamed_entities(companies, text)) < len(companies) for text in (message, question)):
        return None
    base = question.strip()
    options = [f"{base} ({ENTITY.one} {c})" for c in companies[:COMPANY_OPTIONS]] + [f"{base} (for all {ENTITY.many})"]
    listed = ", ".join(companies[:COMPANIES_LISTED])
    if len(companies) > COMPANIES_LISTED:
        listed += " and others"
    text = (f"Which {ENTITY.one} do you mean? {ENTITY.many.capitalize()} with data include: {listed}. "
            f"Choose an option, type a {ENTITY.one}, or ask for all {ENTITY.many}.")
    return text, options
