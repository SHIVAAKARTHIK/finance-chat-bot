"""Agents that get, with every task, what the knowledge base says about it: concepts, area rules, likely tables, examples."""
from __future__ import annotations

from typing import Any

from .access.rbac import UserAccess
from .knowledge.loader import Knowledge
from .runtime.agent import Agent
from .knowledge.values import value_hints
from .runtime.tools import RunContext, Tool

KNOWLEDGE_EXAMPLES = 3
LIKELY_TABLES = 4  # named with each task, so a table search is not needed first


def with_rules(prompt: str, kb: Knowledge) -> str:
    return f"{prompt}\n\n---\n\n{kb.rules.strip()}" if kb.rules else prompt


# find_value is there only with RESOLVE_VALUES_ENABLED
CATALOG_TOOLS = ("search_tables", "describe_table", "get_join_path", "get_column_values", "find_value", "get_glossary")
SQL_TOOLS = ("describe_table", "get_join_path", "get_column_values", "find_value", "resolve_period", "resolve_entity", "run_sql", "calculate")


def pick_tools(tools: dict[str, Tool], names: tuple[str, ...]) -> list[Tool]:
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
                 *self.more_context(task, allowed), table_plans(ctx)]
        return "\n\n".join(p for p in parts if p) or None

    def more_context(self, task: str, allowed: list[str] | None) -> list[str]:
        return []


TABLE_PLANS_KEY = "table_plans"  # RunContext.extras: [text], the table plans made for this question
PLANS_SHOWN = 3


def table_plans(ctx: RunContext) -> str:
    plans = ctx.extras.get(TABLE_PLANS_KEY) or []
    return ("Table plans made for this question, exactly as written (use the one that fits this task):\n\n"
            + "\n\n".join(plans[-PLANS_SHOWN:])) if plans else ""


class SqlAgent(KnowledgeAgent):
    def more_context(self, task: str, allowed: list[str] | None) -> list[str]:
        examples = self.kb.similar_examples(task, k=KNOWLEDGE_EXAMPLES, domains=allowed)
        parts = [likely_tables(self.kb, task, allowed)]
        if hints := value_hints(self.kb, task, self.kb.candidate_tables(task, allowed), allowed):
            parts.append("Stored values that the task names (use the one that is meant):\n" + "\n".join(f"- {h}" for h in hints))
        return [*parts, format_examples(examples)] if examples else parts


def likely_tables(kb: Knowledge, task: str, allowed: list[str] | None) -> str:
    """Names and purposes of the tables the knowledge files rank first for this task."""
    ids = kb.candidate_tables(task, allowed, k=LIKELY_TABLES)
    lines = [f"- {kb.tables[i].meta.fqn}: {kb.tables[i].meta.purpose}" for i in ids]
    return ("Likely tables for this task (use describe_table for their columns):\n" + "\n".join(lines)) if lines else ""


def format_examples(examples: list[Any]) -> str:
    blocks = []
    for e in examples:
        note = f"\nNote: {e.notes}" if e.notes else ""
        blocks.append(f"Q: {e.question}{note}\n```sql\n{e.sql.strip()}\n```")
    return ("Similar verified examples (adapt the pattern; check values for this question). The company, period and other "
            "filters of an example belong to its own question: use none that this question does not ask for.\n\n"
            + "\n\n".join(blocks))
