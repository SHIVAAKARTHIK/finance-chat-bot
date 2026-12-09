"""Catalog, SQL and knowledge agents. Prompts live in agents/prompts/*.md; table knowledge in knowledge/."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from ..access.rbac import UserAccess
from ..config import with_catalog
from ..knowledge.loader import Knowledge
from ..llm.types import ModelHandle
from ..runtime.agent import Agent
from ..runtime.tools import RunContext, Tool, ToolContext

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
KNOWLEDGE_EXAMPLES = 3
LIKELY_TABLES = 4  # named to the SQL agent with each task, so a table search is not needed first


# every agent that reads results, table pages or earlier answers gets this rule (the input check has its own wording)
NO_DATA_RULE = ("data_rule", "input_guard")


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    text = with_catalog((PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")).strip()
    if name in NO_DATA_RULE:
        return text
    return f"{text}\n\n{load_prompt('data_rule')}"


INDUSTRIES_TOKEN = "{INDUSTRIES}"  # in the scope text of the prompts; filled from ALLOWED_INDUSTRIES


def scoped(prompt: str, industries: str) -> str:
    """The prompt with the allowed industries written in (a phrase such as "finance and insurance")."""
    return prompt.replace(INDUSTRIES_TOKEN, industries)


def with_rules(prompt: str, kb: Knowledge) -> str:
    return f"{prompt}\n\n---\n\n{kb.rules.strip()}" if kb.rules else prompt


CATALOG_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "description": "The plan in two or three plain sentences."},
        "tables": {"type": "array", "items": {"type": "string"}, "description": "Fully qualified names, anchor first."},
        "columns": {"type": "array", "items": {"type": "string"}, "description": "Columns with their SQL expressions."},
        "joins": {"type": "array", "items": {"type": "string"}, "description": "Join conditions with every key column."},
        "filters": {"type": "array", "items": {"type": "string"}, "description": "Stored filter values, or 'not found'."},
        "caveats": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "tables"],
}

SQL_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "description": "The result in one or two sentences, numbers exactly as returned."},
        "status": {"type": "string", "enum": ["ok", "no_data", "failed"]},
        "result_ids": {"type": "array", "items": {"type": "string"}, "description": "run_sql result ids holding the answer."},
        "explanation": {"type": "string", "description": "The calculation in at most two business sentences, no SQL words."},
        "caveats": {"type": "array", "items": {"type": "string"}, "description": "At most three short lines."},
    },
    "required": ["answer", "status", "result_ids", "explanation"],
}

CATALOG_TOOLS = ("search_tables", "describe_table", "get_join_path", "get_column_values", "get_glossary")
SQL_TOOLS = ("describe_table", "get_join_path", "get_column_values", "resolve_period", "resolve_entity", "run_sql", "calculate")


def _pick(tools: dict[str, Tool], names: tuple[str, ...]) -> list[Tool]:
    return [tools[n] for n in names if n in tools]


def domain_notes_block(kb: Knowledge, domains: list[str]) -> str:
    notes = kb.notes_for(domains)
    return f"Rules for the business areas of this task (follow them):\n\n{notes}" if notes else ""


def concept_block(kb: Knowledge, chosen: list[Any]) -> str:
    text = kb.concept_context(chosen)
    return ("Business concepts of this task (use these tables, conditions, calculations and joins):\n\n"
            + text) if text else ""


class KnowledgeAgent(Agent):
    """An agent that receives, with every task, the business concepts and the rules of the areas the task is about."""

    def __init__(self, *args: Any, kb: Knowledge, **kw: Any):
        super().__init__(*args, **kw)
        self.kb = kb

    async def extra_context(self, task: str, ctx: RunContext) -> str | None:
        user = ctx.user
        allowed = user.domains if isinstance(user, UserAccess) else None
        chosen = self.kb.concepts_for(task, allowed, self.kb.candidate_tables(task, allowed))
        parts = [concept_block(self.kb, chosen), domain_notes_block(self.kb, self.kb.domains_for(task, allowed)),
                 *self.more_context(task, allowed)]
        return "\n\n".join(p for p in parts if p) or None

    def more_context(self, task: str, allowed: list[str] | None) -> list[str]:
        return []


class SqlAgent(KnowledgeAgent):
    def more_context(self, task: str, allowed: list[str] | None) -> list[str]:
        examples = self.kb.similar_examples(task, k=KNOWLEDGE_EXAMPLES, domains=allowed)
        parts = [likely_tables(self.kb, task, allowed)]
        return [*parts, format_examples(examples)] if examples else parts


def likely_tables(kb: Knowledge, task: str, allowed: list[str] | None) -> str:
    """Names and purposes of the tables the knowledge files rank first for this task."""
    ids = kb.candidate_tables(task, allowed, k=LIKELY_TABLES)
    lines = [f"- {kb.tables[i].meta.fqn}: {kb.tables[i].meta.purpose}" for i in ids]
    return ("Likely tables for this task (use describe_table for their columns):\n" + "\n".join(lines)) if lines else ""


def build_catalog_agent(llm: ModelHandle, tools: dict[str, Tool], kb: Knowledge, **kw: Any) -> Agent:
    return KnowledgeAgent(
        "catalog_agent",
        with_rules(load_prompt("catalog"), kb),
        llm,
        _pick(tools, CATALOG_TOOLS),
        kb=kb,
        description="Find the tables, columns, approved joins, stored filter values and caveats for a data task. "
                    "Returns a plan for the SQL agent.",
        output_schema=CATALOG_SCHEMA,
        **kw,
    )


def format_examples(examples: list[Any]) -> str:
    blocks = []
    for e in examples:
        note = f"\nNote: {e.notes}" if e.notes else ""
        blocks.append(f"Q: {e.question}{note}\n```sql\n{e.sql.strip()}\n```")
    return ("Similar verified examples (adapt the pattern; check values for this question). The company, period and other "
            "filters of an example belong to its own question: use none that this question does not ask for.\n\n"
            + "\n\n".join(blocks))



def build_sql_agent(llm: ModelHandle, tools: dict[str, Tool], kb: Knowledge, **kw: Any) -> SqlAgent:
    return SqlAgent(
        "sql_agent",
        with_rules(load_prompt("sql"), kb),
        llm,
        _pick(tools, SQL_TOOLS),
        kb=kb,
        description="Write and run Databricks SQL for one data question, repair it on errors or empty results, and "
                    "return the answer, result_ids and a business explanation. Pass the catalog result in 'context'.",
        output_schema=SQL_SCHEMA,
        **kw,
    )


KNOWLEDGE_KEY = "knowledge_answers"  # RunContext.extras: general-knowledge texts given to the supervisor


def build_knowledge_agent(llm: ModelHandle, tools: dict[str, Tool], **kw: Any) -> Agent:
    return Agent(
        "knowledge_agent",
        load_prompt("knowledge"),
        llm,
        _pick(tools, ("get_glossary",)),
        description="Answer a general question (concepts, standards, regulation, how-to) from model knowledge, only about "
                    "the allowed industries. No company data, no web.",
        max_steps=4,
        **kw,
    )


def knowledge_tool(agent: Agent) -> Tool:
    """ask_knowledge_agent that also records the text (its numbers are general knowledge, labelled as such)."""
    base = agent.as_tool()

    async def handler(args: dict[str, Any], tctx: ToolContext) -> Any:
        result = await base.handler(args, tctx)
        tctx.run.extras.setdefault(KNOWLEDGE_KEY, []).append(result.answer)
        return result

    return Tool(spec=base.spec, handler=handler)


ANALYST_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "description": "The conclusion, numbers exactly as returned or calculated."},
        "steps": {"type": "array", "items": {"type": "string"}, "description": "At most five short business lines."},
        "result_ids": {"type": "array", "items": {"type": "string"}},
        "status": {"type": "string", "enum": ["ok", "partial", "failed"]},
        "caveats": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "steps", "status"],
}

ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "files": {"type": "array", "items": {"type": "string"}},
        "status": {"type": "string", "enum": ["ok", "failed"]},
    },
    "required": ["answer", "status"],
}


def build_analyst_agent(llm: ModelHandle, sql_agent_tool: Tool, tools: dict[str, Tool], **kw: Any) -> Agent:
    return Agent(
        "analyst_agent",
        with_rules(load_prompt("analyst"), kw.pop("kb")),
        llm,
        [sql_agent_tool, *_pick(tools, ("calculate", "get_glossary"))],
        description="Answer a multi-step question (comparison, trend, variance, ratio, top-N with context): splits it into "
                    "sub-questions for the SQL agent and combines the results with calculations.",
        output_schema=ANALYST_SCHEMA,
        **kw,
    )


def build_action_agent(llm: ModelHandle, action_tools: list[Tool], **kw: Any) -> Agent:
    return Agent(
        "action_agent",
        load_prompt("action"),
        llm,
        action_tools,
        description="Create files: an Excel export of query results or a saved report (Markdown + Excel). Give the "
                    "result ids to include. Nothing is emailed, shared or sent.",
        output_schema=ACTION_SCHEMA,
        max_steps=6,
        **kw,
    )
