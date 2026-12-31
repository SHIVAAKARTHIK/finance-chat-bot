"""The table plan: made in code when the question clearly names its data, and handed to the SQL agent as it was written.

CATALOG_PLAN_IN_CODE_ENABLED: the first `ask_catalog_agent` of a question is answered here, without a model call, when the
knowledge base leaves no doubt about the tables. Asked again, the catalog agent itself runs: the lead agent was not satisfied.
CATALOG_PLAN_HANDOFF_ENABLED: every plan goes to the SQL agent word for word (text2sql_kit/agents.py `table_plans`)."""
from __future__ import annotations

import json
from typing import Any

from text2sql_kit.access.rbac import UserAccess
from text2sql_kit.agents import TABLE_PLANS_KEY
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.knowledge.prune import matching_columns
from text2sql_kit.knowledge.values import value_hints
from text2sql_kit.runtime.agent import Agent, AgentResult
from text2sql_kit.runtime.tools import Tool, ToolContext

MADE_KEY = "table_plan_made_in_code"  # RunContext.extras
COLUMNS_SHOWN = 12


def _column_lines(kb: Knowledge, table: str, task: str) -> list[str]:
    page = kb.tables[table]
    names = [*matching_columns(page, task)[:COLUMNS_SHOWN], *page.meta.period_columns, *([page.meta.entity_column] if page.meta.entity_column else [])]
    out = []
    for name in dict.fromkeys(names):
        c = page.column(name)
        if c is not None and not c.pii:
            out.append(f"{page.meta.fqn}.{c.name}: {c.sql or c.name}" + (f" ({c.meaning})" if c.meaning else ""))
    return out


def plan_in_code(kb: Knowledge, task: str, allowed: list[str] | None) -> dict[str, Any] | None:
    """The plan in the shape of the catalog agent's report, or None when the tables are not certain."""
    tables = kb.sure_tables(task, allowed)
    if not tables:
        return None
    anchor, ok = kb.tables[tables[0]], kb.searchable(allowed)
    paths = [kb.join_path(anchor.id, t) or [] for t in tables[1:]]
    # the lookup tables behind the keys of the main table: companies and periods are named by their labels
    keys = {k.upper() for k in (*anchor.meta.period_columns, anchor.meta.entity_column or "") if k.upper().endswith("_KEY")}
    paths += [[j] for j in kb.joins if j.status == "approved" and anchor.id in (j.from_, j.to) and j.other(anchor.id) in ok
              and kb.tables[j.other(anchor.id)].meta.type == "dim"
              and keys & {pair[0 if j.from_ == anchor.id else 1].upper() for pair in j.keys}]
    joins = []
    for j in (j for path in paths for j in path):
        a, b = kb.tables[j.from_].meta.fqn, kb.tables[j.to].meta.fqn
        joins.append(f"{a} -> {b}: {j.condition(a, b)}")
    pages = [kb.tables[t] for t in tables]
    return {
        "answer": f"The task names its data: read {', '.join(p.meta.fqn for p in pages)}. {anchor.meta.purpose}",
        "tables": [p.meta.fqn for p in pages],
        "columns": [line for t in tables for line in _column_lines(kb, t, task)],
        "joins": list(dict.fromkeys(joins)),
        "filters": value_hints(kb, task, tables, allowed) or ["not checked: look up each named value before filtering on it"],
        "caveats": [f"{p.meta.fqn}: {i.note}" for p in pages for i in p.meta.known_issues],
    }


def catalog_tool(agent: Agent, kb: Knowledge, *, in_code: bool, handoff: bool) -> Tool:
    """ask_catalog_agent with the two switches. With both off it is the agent's own tool."""
    base = agent.as_tool()
    if not (in_code or handoff):
        return base

    async def handler(args: dict[str, Any], tctx: ToolContext) -> Any:
        task, run = str(args.get("task") or ""), tctx.run
        user = run.user
        plan = None
        if in_code and not run.extras.get(MADE_KEY) and isinstance(user, UserAccess) and user.has_access:
            plan = plan_in_code(kb, task, user.domains)
        if plan is not None:
            run.extras[MADE_KEY] = True
            result = AgentResult(agent=agent.name, status="final", answer=plan["answer"], data=plan, stop_reason="table_plan_in_code",
                                 steps=0, llm_calls=0)
            await run.tracer.emit("tool_call", agent=agent.name, step=0, name="table_plan_in_code",
                                  payload={"input": task, "output": plan["tables"]})
        else:
            result = await base.handler(args, tctx)
        if handoff and (result.data or {}).get("tables"):
            run.extras.setdefault(TABLE_PLANS_KEY, []).append(
                f"### Plan for: {task}\n{json.dumps(result.data, ensure_ascii=False, indent=1, default=str)}")
        return result

    return Tool(spec=base.spec, handler=handler)
