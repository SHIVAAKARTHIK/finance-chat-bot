"""Text2SQL: ask a question in plain words, get an answer from the database. The shortest way to use the kit.

    from text2sql_kit.app import Text2SQL
    bot = Text2SQL(about="the public library")      # settings from the environment, knowledge from KNOWLEDGE_DIR
    answer = await bot.ask("How many books are overdue?")

One agent with the data tools, on the engine chosen by REACT_ENGINE. A project that needs more (routing, several agents, memory)
builds on the same parts: see README.md. One project per process.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .config import KitSettings, get_profile, get_settings, use_settings, with_catalog

AGENT = "data_agent"
RESULT_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "partial", "clarification", "declined"]},
        "answer": {"type": "string"},
        "how_calculated": {"type": "string"},
        "result_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "answer"],
}


class Answer(BaseModel):
    status: str  # answered | partial | clarification | declined
    answer: str
    how_calculated: str = ""
    sql: list[str] = Field(default_factory=list)  # every query that ran
    tables: list[dict[str, Any]] = Field(default_factory=list)  # {"columns", "rows"} of the results behind the answer
    unsupported_numbers: list[str] = Field(default_factory=list)  # numbers still in no result: show them with a warning
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class Text2SQL:
    def __init__(self, *, settings: KitSettings | None = None, profile: Any = None, llm: Any = None, database: Any = None,
                 about: str = "the company's data", sinks: list[Any] | None = None, clean_results: bool = True):
        """`llm`: a ModelHandle (default: the model of the settings). `database`: an object with
        `async query(sql, timeout_s=...) -> QueryResult` (default: Databricks, from the settings). `sinks`: where trace events go.
        `clean_results`: remove contact details, credentials and storage paths from query results."""
        if settings is not None:
            use_settings(settings, profile)
        # imported here: these modules read the settings when they are loaded
        from .access.rbac import Role, UserAccess
        from .agents import CATALOG_TOOLS, SQL_TOOLS, SqlAgent, pick_tools, with_rules
        from .knowledge.loader import Knowledge
        from .llm.factory import sql_model
        from .tools import DataDeps, TTLCache, build_data_tools, build_mcp_client

        self.settings = s = get_settings()
        self.sinks = list(sinks or [])
        self.knowledge = Knowledge.load(s.knowledge_path, catalog=s.databricks_catalog, examples=s.sql_examples_enabled, gold=s.gold_required)
        self.deps = deps = DataDeps(kb=self.knowledge, mcp=database or build_mcp_client(s), settings=s, cache=TTLCache(s.column_values_cache_seconds),
                        guardrails=_CleanResults() if clean_results else None)
        self.everyone = UserAccess(user_id="anyone", role=Role(name="all", domains=["*"]))  # personal data masked
        entity = get_profile().entity
        prompt = with_catalog((Path(__file__).parent / "prompts" / "text2sql.md").read_text(encoding="utf-8"))
        prompt = prompt.replace("{about}", about).replace("{one}", entity.one).replace("{many}", entity.many)
        names = tuple(dict.fromkeys((*CATALOG_TOOLS, *SQL_TOOLS)))
        self.agent = SqlAgent(AGENT, with_rules(prompt, self.knowledge), llm or sql_model(s), pick_tools(build_data_tools(deps), names),
                              kb=self.knowledge, output_schema=RESULT_SCHEMA)

    async def ask(self, question: str, *, user: Any = None, context: str | None = None) -> Answer:
        """`user`: a UserAccess (access/rbac.py). Default: every business area, personal data masked. `context`: background
        such as earlier turns."""
        from .number_check import add_number_check, allowed_numbers, unsupported_numbers
        from .runtime.tools import Budget, RunContext
        from .tools.calculate import CALC_KEY
        from .tools.run_sql import RESULTS_KEY
        from .tracing.databricks import traced_question
        from .tracing.tracer import Tracer

        user = user or self.everyone
        ctx = RunContext(tracer=Tracer(self.sinks), budget=Budget.from_settings(self.settings), user=user,
                         extras=self.settings.engine_options())
        add_number_check(ctx, AGENT, lambda: [question])
        with traced_question(ctx.tracer):
            result = await self.agent.run(question, ctx, context=context)
        data, results = result.data or {}, ctx.extras.get(RESULTS_KEY, {})
        text, how = str(data.get("answer") or result.answer), str(data.get("how_calculated") or "")
        shown = [results[i] for i in data.get("result_ids") or [] if i in results] or list(results.values())[-1:]
        allowed = allowed_numbers(results.values(), ctx.extras.get(CALC_KEY, []), [question])
        return Answer(
            status=str(data.get("status") or ("answered" if result.status == "final" else "partial")), answer=text, how_calculated=how,
            sql=[r.sql for r in results.values()], tables=[{"columns": r.columns, "rows": r.rows} for r in shown],
            unsupported_numbers=unsupported_numbers(f"{text}\n{how}", allowed), llm_calls=ctx.counters.llm_calls,
            input_tokens=ctx.counters.input_tokens, output_tokens=ctx.counters.output_tokens)


class _CleanResults:
    @staticmethod
    def enabled(name: str) -> bool:
        return name == "content_safety"
