"""run_sql: guardrails -> MCP execute_sql_read_only -> PII masking -> notes. Counts against the SQL budget."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..access.rbac import UserAccess
from ..config import get_settings
from ..audit import log_decision
from ..content import clean_rows
from ..knowledge.loader import Knowledge
from ..knowledge.models import TablePage
from ..runtime.tools import (PII_REFUSED_KEY, GuardrailRefusal, PersonalDataRefusal, RunContext, Tool, ToolContext,
                             ToolError)
from ..tracing.databricks import record_query
from ..tracing.events import utcnow
from .deps import DataDeps, access_of
from .mcp_client import McpError, McpQueryError, McpTimeout
from .sql_guard import GuardError, PiiRefusal, guard_sql, unknown_values

MASK = "<masked>"
RESULTS_KEY = "sql_results"  # RunContext.extras[RESULTS_KEY] = {result_id: SqlResult}
FAILED_KEY = "sql_failed"  # RunContext.extras[FAILED_KEY] = [(sql, why it did not run)], for the audit trail only


AREAS_KEY = "question_areas"  # RunContext.extras: the business areas the question is about (SQL_ROUTED_TABLES)
AREA_REFUSED_KEY = "area_refused"  # RunContext.extras: tables already refused once for their area
VALUE_REFUSED_KEY = "value_refused"  # RunContext.extras: filter values already refused once


class SqlResult(BaseModel):
    result_id: str = ""
    columns: list[str] = Field(default_factory=list)
    column_types: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)  # all returned rows (<= SQL_ROW_LIMIT)
    row_count: int = 0
    truncated: bool = False
    notes: list[str] = Field(default_factory=list)
    sql: str = ""
    tables: list[str] = Field(default_factory=list)
    rows_to_model: int = 50
    skipped_checks: list[str] = Field(default_factory=list)  # checks that are on but could not read the query

    def records(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, r)) for r in self.rows]

    def for_model(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "result_id": self.result_id,
            "columns": self.columns,
            "rows": self.rows[: self.rows_to_model],
            "row_count": self.row_count,
        }
        if self.row_count > self.rows_to_model:
            out["rows_shown"] = self.rows_to_model
        if self.truncated:
            out["truncated"] = True
        if self.notes:
            out["notes"] = self.notes
        return out


def _duplicate_note(page) -> str:
    grain = ", ".join(page.meta.primary_key) or "the grain"
    issue = next(i for i in page.meta.known_issues if i.code == "duplicates")
    return (
        f"{page.meta.fqn} may hold duplicate loads ({issue.note.split('.')[0].strip()}). Check duplicates at the grain "
        f"({grain}) before trusting counts or sums; warn the user, and deduplicate only if the answer says so."
    )


def check_problem_cap(run: RunContext, cap: int) -> None:
    problems = len(run.extras.get(FAILED_KEY, [])) + sum(not r.row_count for r in run.extras.get(RESULTS_KEY, {}).values())
    if cap and problems >= cap:
        raise ToolError(f"No more queries for this question: {problems} were refused, failed or returned nothing. Report what "
                        "was found and say plainly what is missing.")


def check_areas(run: RunContext, pages: list[TablePage], areas: dict[str, str]) -> None:
    """Refuse, once per table, a table of a business area the question is not about. Lookup tables serve every area."""
    asked = run.extras.get(AREAS_KEY)
    if not asked:
        return
    seen: set[str] = run.extras.setdefault(AREA_REFUSED_KEY, set())
    other = [p for p in pages if p.meta.type != "dim" and p.meta.domain and p.meta.domain not in asked and p.id not in seen]
    if other:
        seen.update(p.id for p in other)
        named = ", ".join(f"{p.meta.fqn} ({areas.get(p.meta.domain or '', p.meta.domain)})" for p in other)
        raise ToolError(f"The question is about {', '.join(areas.get(a, a) for a in sorted(asked))}, but this query reads {named}. "
                        "Use a table of the right area. If the question really needs this one, send the same query again.")


def check_values(run: RunContext, sql: str, kb: Knowledge) -> None:
    """Refuse, once per value, a filter on a value its column did not hold when the index was built. Data moves on, so the same
    query sent again runs."""
    seen: set[tuple[str, str, str]] = run.extras.setdefault(VALUE_REFUSED_KEY, set())
    new = [u for u in unknown_values(sql, kb) if u[:3] not in seen]
    if new:
        seen.update(u[:3] for u in new)
        named = " ".join(f"{column} of {table} has no value '{value}'." + (f" Stored: {', '.join(repr(c) for c in close)}." if close else "")
                         for table, column, value, close in new)
        raise ToolError(f"{named} Check the spelling, capitals and spaces with get_column_values. If the value is right (it may be "
                        "new), send the same query again.")


async def execute_guarded(sql: str, deps: DataDeps, access: UserAccess | None, run: RunContext | None = None) -> SqlResult:
    """Run one query through every guardrail. Raises ToolError with a fixable message on refusal or failure."""
    s = deps.settings
    if run is not None:
        check_problem_cap(run, s.sql_problem_cap)
    try:
        guarded = guard_sql(sql, deps.kb, access, s.sql_row_limit, columns=s.sql_check_columns,
                            source_rules=s.sql_source_rules and run is not None)  # not for the lookups of stored values
    except PiiRefusal as exc:
        raise PersonalDataRefusal(str(exc)) from exc
    except GuardError as exc:
        raise GuardrailRefusal(str(exc)) from exc
    if run is not None and s.sql_routed_tables:
        check_areas(run, guarded.tables, deps.kb.domains)
    if run is not None and deps.kb.check_values:
        check_values(run, sql, deps.kb)
    started = utcnow()
    try:
        try:
            qr = await deps.mcp.query(guarded.sql, timeout_s=s.sql_timeout_seconds)
        except Exception as exc:
            await record_query(guarded.sql, started, f"failed via {s.data_access}: {type(exc).__name__}", failed=True)
            raise
        await record_query(guarded.sql, started, f"{len(qr.rows)} rows via {s.data_access}")
    except McpQueryError as exc:
        raise ToolError(f"Databricks rejected the query: {exc} Fix the SQL and try again.") from exc
    except McpTimeout as exc:
        raise ToolError(f"The query did not finish within {s.sql_timeout_seconds:.0f} seconds; narrow it and retry.") from exc
    except McpError as exc:
        raise ToolError(f"The data service is not reachable right now ({exc}). Try again later; do not guess numbers.") from exc

    columns = [c.name for c in qr.columns]
    rows = [list(r) for r in qr.rows]
    masked_idx = [i for i, c in enumerate(columns) if c.lower() in guarded.masked_columns]
    for r in rows:
        for i in masked_idx:
            if r[i] is not None:
                r[i] = MASK
    notes: list[str] = list(guarded.notes)
    # company content safety: contact details, credentials and storage paths never reach the model, tables or files
    if deps.guardrails is not None and deps.guardrails.enabled("content_safety") and clean_rows(columns, rows):
        notes.append("Some contact details or internal values were removed from the results.")
    if masked_idx:
        notes.append(f"Personal data in {', '.join(columns[i] for i in masked_idx)} is masked for this user's role.")
    for page in guarded.tables:
        if page.meta.has_issue("duplicates"):
            notes.append(_duplicate_note(page))
    if qr.truncated or len(rows) >= s.sql_row_limit:
        notes.append(f"Result limited to {len(rows)} rows; aggregate in SQL instead of reading raw rows.")
    if not rows:
        notes.append(
            "No rows returned. Before concluding there is no data, check the filter values with get_column_values "
            "(spelling, spaces, case, period labels)."
        )
    return SqlResult(
        columns=columns,
        column_types=[c.type for c in qr.columns],
        rows=rows,
        row_count=len(rows),
        truncated=bool(qr.truncated or len(rows) >= s.sql_row_limit),
        notes=notes,
        sql=guarded.sql,
        tables=[p.meta.fqn for p in guarded.tables],
        rows_to_model=s.sql_rows_to_model,
        skipped_checks=guarded.skipped,
    )


def register_result(run: RunContext, result: SqlResult) -> SqlResult:
    """Keep the result for this question (calculate, answer tables, number check) and give it an id (r1, r2, ...)."""
    store = run.extras.setdefault(RESULTS_KEY, {})
    result.result_id = f"r{len(store) + 1}"
    store[result.result_id] = result
    return result


async def audit_query(run: RunContext, result: SqlResult) -> None:
    """The data guardrails let this query through: record what it read and what was masked or removed."""
    guarded = [n for n in result.notes if "masked" in n or "removed" in n]
    await log_decision(run, "data_check", "change" if guarded else "allow", "data_access",
                       " ".join([f"read-only query on {', '.join(result.tables) or 'no table'}.", *guarded]))


def make_run_sql_tool(deps: DataDeps) -> Tool:
    from ..llm.types import ToolSpec

    spec = ToolSpec(
        name="run_sql",
        description=(
            "Run ONE read-only Databricks SQL query (SELECT or WITH ... SELECT) against catalog tables. "
            "Use fully qualified names (" + get_settings().databricks_catalog + ".<schema>.<table>) and approved joins with the full key. "
            "Returns columns, up to 50 rows, row_count, notes and a result_id usable in calculate. "
            "Refusals and database errors come back as plain messages: read them, fix the SQL and retry."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "A single SELECT statement."},
                "purpose": {"type": "string", "description": "One line: what this query answers (for the audit trail)."},
            },
            "required": ["sql"],
        },
    )

    async def handler(args: dict[str, Any], tctx: ToolContext) -> SqlResult:
        sql = str(args.get("sql") or "").strip()
        if not sql:
            raise ToolError("Provide the SQL to run in the 'sql' argument.")
        try:
            result = await execute_guarded(sql, deps, access_of(tctx), tctx.run)
        except ToolError as exc:  # refused or rejected: not a result, but the audit trail keeps the query that was tried
            tctx.run.extras.setdefault(FAILED_KEY, []).append((sql, str(exc)))
            if isinstance(exc, PersonalDataRefusal):
                tctx.run.extras[PII_REFUSED_KEY] = True
            raise
        await audit_query(tctx.run, result)
        return register_result(tctx.run, result)

    return Tool(spec=spec, handler=handler, counts_as_sql=True)
