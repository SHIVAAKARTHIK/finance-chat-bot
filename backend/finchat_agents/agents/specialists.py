"""Catalog, SQL and knowledge agents. Prompts live in agents/prompts/*.md; industry wording and table knowledge
in the industry pack (pack.py)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from ..config import with_catalog
from text2sql_kit.agents import (CATALOG_TOOLS, SQL_TOOLS, KnowledgeAgent, SqlAgent, concept_block,  # noqa: F401
                                 domain_notes_block, format_examples, likely_tables, pick_tools as _pick, with_rules)
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm.types import ModelHandle
from ..pack import get_pack, with_pack
from text2sql_kit.runtime.agent import Agent
from text2sql_kit.runtime.tools import Tool, ToolContext, ToolError

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


# every agent that reads results, table pages or earlier answers gets this rule (the input check has its own wording)
NO_DATA_RULE = ("data_rule", "input_guard", "gaps", "answer_writer_refs", "shared_policy")  # the last three are added to a prompt that has it


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    text = with_pack(with_catalog((PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8"))).strip()
    if name in NO_DATA_RULE:
        return text
    return f"{text}\n\n{load_prompt('data_rule')}"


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
                    f"{get_pack().wording.subject}. No company data, no web.",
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


def limited_tasks(base: Tool, limit: int, parallel: bool) -> Tool:
    """The SQL agent as the analyst sees it: at most `limit` tasks in one analysis (0 = no limit)."""
    async def handler(args: dict[str, Any], tctx: ToolContext) -> Any:
        # one run context per analysis; keeping it in the entry keeps its id unique
        runs = tctx.run.extras.setdefault(ANALYST_TASKS_KEY, {})
        entry = runs.setdefault(id(tctx.run), [tctx.run, 0])
        if entry[1] >= limit:
            raise ToolError(f"No more tasks for the SQL agent in this analysis (at most {limit}). Combine the results you have with "
                            "calculate and say plainly what is missing.")
        entry[1] += 1
        return await base.handler(args, tctx)

    return Tool(spec=base.spec, handler=handler if limit else base.handler, parallel_safe=parallel)


ANALYST_TASKS_KEY = "analyst_tasks"  # RunContext.extras: the SQL tasks each analysis has used


def build_analyst_agent(llm: ModelHandle, sql_agent_tool: Tool, tools: dict[str, Tool], *, max_tasks: int = 0, parallel: bool = True,
                        **kw: Any) -> Agent:
    return Agent(
        "analyst_agent",
        with_rules(load_prompt("analyst"), kw.pop("kb")),
        llm,
        [limited_tasks(sql_agent_tool, max_tasks, parallel), *_pick(tools, ("calculate", "get_glossary"))],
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
