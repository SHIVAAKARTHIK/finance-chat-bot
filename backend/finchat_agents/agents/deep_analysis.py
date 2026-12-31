"""Deep analysis: one agent with the data tools in its own hands, for complex questions (DEEP_ANALYSIS=true).

The supervisor hands work to other agents and only reads their summaries. This agent searches the tables, runs the
queries and reads the rows itself, so what one result shows can decide the next step. It runs on whatever REACT_ENGINE is set. All guardrails stay in the tools.

Its result is checked in code before it is accepted: numbers that are in no query result go back to it to be corrected.
"""
from __future__ import annotations

from typing import Any

from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm.types import ModelHandle
from text2sql_kit.runtime.tools import RunContext, Tool
from text2sql_kit.number_check import add_number_check as _check
from .specialists import CATALOG_TOOLS, KNOWLEDGE_KEY, SQL_TOOLS, SqlAgent, _pick, load_prompt, with_rules
from .supervisor import SUPERVISOR_SCHEMA

NAME = "analysis_agent"
MAX_TOKENS = 8192


def build_deep_agent(llm: ModelHandle, tools: dict[str, Tool], more: list[Tool], kb: Knowledge, **kw: Any) -> SqlAgent:
    names = tuple(dict.fromkeys((*CATALOG_TOOLS, *SQL_TOOLS)))
    return SqlAgent(NAME, with_rules(load_prompt("deep_analysis"), kb), llm, [*_pick(tools, names), *more], kb=kb,
                    description="Answer a complex data question with the data tools.", output_schema=SUPERVISOR_SCHEMA,
                    max_tokens=MAX_TOKENS, **kw)


def add_number_check(ctx: RunContext, texts: list[str], *, agent: str = NAME, cited_only: bool = False) -> None:
    """Have the engine check this agent's result. `texts`: the question and what came with it (their numbers are fine)."""

    _check(ctx, agent, lambda: [*texts, *ctx.extras.get(KNOWLEDGE_KEY, [])], cited_only=cited_only)
