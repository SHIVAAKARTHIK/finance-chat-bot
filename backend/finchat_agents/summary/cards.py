"""Card text and the overview of an area (gpt-oss, number-checked), and the investigator for big changes whose metric has no
reason queries (v3 SQL agent, 2 queries)."""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from text2sql_kit.access.rbac import UserAccess
from text2sql_kit.number_check import allowed_numbers, unsupported_numbers
from ..agents.specialists import load_prompt
from text2sql_kit.llm.types import ModelHandle
from text2sql_kit.runtime.agent import Agent
from text2sql_kit.runtime.tools import Budget, Counters, RunContext
from text2sql_kit.tools.run_sql import RESULTS_KEY
from text2sql_kit.tracing.tracer import Tracer
from .facts import Fact, reasons_text, show as _fmt

INVESTIGATOR_SQL_BUDGET = 2
NO_CAUSE = "No clear reason was found in the data."

CARDS_SCHEMA = {
    "type": "object",
    "properties": {"cards": {"type": "array", "items": {"type": "object", "properties": {
        "fact_id": {"type": "string"}, "title": {"type": "string"}, "card_text": {"type": "string"}},
        "required": ["fact_id", "title", "card_text"]}}},
    "required": ["cards"],
}


OVERVIEW_SCHEMA = {"type": "object", "properties": {"overview": {"type": "string"}}, "required": ["overview"]}


class CardText(BaseModel):
    title: str
    card_text: str
    fallback: bool = False  # True when the model text failed the number check (plain wording used instead)


class Investigation(BaseModel):
    status: str  # explained | no_cause_found | failed
    explanation: str
    sql: list[str] = Field(default_factory=list)


def fact_numbers(f: Fact) -> list[Decimal]:
    texts = [f.metric_name, f.period_label or "", f.comparison_label or "", *(p.name for p in f.parts)]
    extras = [v for v in (f.current_value, f.previous_value, f.change_abs, f.change_pct) if v is not None]
    extras += [v for p in f.parts for v in (p.current_value, p.previous_value, p.change) if v is not None]
    return allowed_numbers([], extras, texts)


def plain_card(f: Fact) -> CardText:
    """Deterministic wording built from the fact only (used when the model text fails the number check)."""
    title = f.metric_name if len(f.metric_name) <= 60 else f.metric_name[:57] + "..."
    if f.change_abs is not None and f.previous_value is not None:
        pct = f" ({f.change_pct:+}%)" if f.change_pct is not None else ""
        text = (f"{f.metric_name} was {_fmt(f.current_value)} in {f.period_label}, compared with "
                f"{_fmt(f.previous_value)} in {(f.comparison_label or '').removeprefix('vs ')}{pct}.")
    else:
        text = f"{f.metric_name} was {_fmt(f.current_value)} in {f.period_label}."
    if f.parts:
        text += " Also: " + ", ".join(
            f"{p.name} {_fmt(p.current_value)}" + (f" (was {_fmt(p.previous_value)})" if p.previous_value is not None else "") for p in f.parts) + "."
    if f.unit:
        text += f" Unit: {f.unit}."
    if f.notes:
        text += " The source has duplicate loads, so the figure may include duplicates."
    return CardText(title=title, card_text=text, fallback=True)


def _fact_payload(f: Fact) -> dict[str, Any]:
    return {
        "fact_id": f.fact_id, "name": f.metric_name, "period": f.period_label, "comparison": f.comparison_label,
        "current": f.current_value, "previous": f.previous_value, "change": f.change_abs, "change_pct": f.change_pct,
        "card_type": f.card_type, "notes": f.notes, "unit": f.unit, "assessment": f.assessment,
        "related": [{"name": p.name, "current": p.current_value, "previous": p.previous_value} for p in f.parts],
    }


class CardWriter:
    def __init__(self, llm: ModelHandle):
        self.agent = Agent("summary_card_writer", load_prompt("summary_cards"), llm, [], output_schema=CARDS_SCHEMA,
                           max_steps=2, max_tokens=3000, temperature=0.2)
        self.overview_agent = Agent("summary_overview_writer", load_prompt("summary_overview"), llm, [], output_schema=OVERVIEW_SCHEMA,
                                    max_steps=2, max_tokens=1500, temperature=0.2)

    async def write(self, facts: list[Fact], ctx: RunContext) -> dict[str, CardText]:
        out: dict[str, CardText] = {}
        if not facts:
            return out
        try:
            result = await self.agent.run(
                "Write one card per fact:\n" + json.dumps([_fact_payload(f) for f in facts], default=str, indent=1), ctx)
            cards = (result.data or {}).get("cards") or []
        except Exception:  # the model is unavailable: plain cards keep the run going
            cards = []
        by_id = {f.fact_id: f for f in facts}
        for c in cards:
            f = by_id.get(str(c.get("fact_id")))
            if f is None or f.fact_id in out:
                continue
            title, text = str(c.get("title") or "").strip(), str(c.get("card_text") or "").strip()
            if title and text and not unsupported_numbers(f"{title}\n{text}", fact_numbers(f)):
                out[f.fact_id] = CardText(title=title[:120], card_text=text)
        for f in facts:
            out.setdefault(f.fact_id, plain_card(f))
        return out


    async def overview(self, area: str, cards: list[tuple[Fact, CardText]], ctx: RunContext) -> str:
        """Three to five sentences on top of an area's cards. A text with a figure that is on no card is not used."""
        changes = [(f, c) for f, c in cards if f.card_type == "key_change"]
        if not changes:
            return "No change in this area passed the limits. The cards show the current figures."
        plain = " ".join([f"{len(changes)} change{'s' if len(changes) > 1 else ''} stand{'' if len(changes) > 1 else 's'} out.",
                          *(c.card_text for _, c in changes[:2])])
        payload = [{"rank": f.rank, "title": c.title, "text": c.card_text, "reasons": reasons_text(f), "assessment": f.assessment,
                    "period": f.period_label, "big_change": f.flagged} for f, c in cards]
        try:
            result = await self.overview_agent.run(f"Area: {area}\nCards:\n" + json.dumps(payload, default=str, indent=1), ctx)
            text = str((result.data or {}).get("overview") or "").strip()
        except Exception:  # the model is unavailable: the plain overview keeps the run going
            return plain
        allowed = [n for f, c in cards for n in fact_numbers(f)]
        allowed += allowed_numbers([], [len(changes), len(cards)], [t for f, c in cards for t in (c.title, c.card_text, reasons_text(f))])
        return text if text and not unsupported_numbers(text, allowed) else plain


def investigation_task(f: Fact) -> str:
    return (
        f"Explain this change. {f.metric_name}: {_fmt(f.current_value)} in {f.period_label}, "
        f"{_fmt(f.previous_value)} {f.comparison_label or ''} (change {_fmt(f.change_abs)}, {f.change_pct}%). "
        f"Find which accounts, sources or entities drove it. Source tables: {', '.join(f.source_tables)}. "
        f"You may run at most {INVESTIGATOR_SQL_BUDGET} queries. If they do not show a clear cause, set status to "
        "no_data and say no cause was found."
    )


async def investigate(sql_agent: Agent, f: Fact, access: UserAccess, tracer: Tracer) -> Investigation:
    ctx = RunContext(tracer=tracer, budget=Budget(max_sql_calls=INVESTIGATOR_SQL_BUDGET, max_steps=6, max_seconds=180),
                     counters=Counters(), user=access)
    try:
        result = await sql_agent.run(investigation_task(f), ctx)
    except Exception as exc:
        return Investigation(status="failed", explanation=f"The investigation could not run ({type(exc).__name__}).")
    sql = [r.sql for r in ctx.extras.get(RESULTS_KEY, {}).values()][:INVESTIGATOR_SQL_BUDGET]
    data = result.data or {}
    answer = str(data.get("answer") or "").strip()
    if result.status != "final" or data.get("status") != "ok" or not answer:
        return Investigation(status="no_cause_found", explanation=NO_CAUSE, sql=sql)
    allowed = allowed_numbers(ctx.extras.get(RESULTS_KEY, {}).values(), [], [investigation_task(f)])
    if unsupported_numbers(answer, allowed):
        return Investigation(status="failed", explanation="The explanation could not be checked against the data.", sql=sql)
    return Investigation(status="explained", explanation=answer, sql=sql)
