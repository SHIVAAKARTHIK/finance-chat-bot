"""Rolling conversation summary (gpt-oss), triggered when the turns not yet in the summary pass a token threshold.

The summary is written per topic (business area), so an earlier topic is not lost when the user moves to another one."""
from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any

from pydantic import BaseModel, Field

from text2sql_kit.llm.types import Message, ModelHandle
from text2sql_kit.runtime.retry import call_with_retry

ANSWER_CHARS = 1500
SUMMARY_MAX_TOKENS = 1000


class TurnRecord(BaseModel):
    turn_index: int
    question: str
    answer: str = ""
    domains: list[str] = Field(default_factory=list)  # business areas of the tables the answer used
    entities: list[str] = Field(default_factory=list)  # entity / period filters the answer's SQL used
    periods: list[str] = Field(default_factory=list)
    asked_at: dt.datetime | None = None  # for CONVERSATION_IDLE_MINUTES


def estimate_tokens(text: str) -> int:
    """Rough token count (about 4 characters per token); good enough for a threshold."""
    return (len(text) + 3) // 4


def context_tokens(summary: str | None, turns: list[TurnRecord]) -> int:
    return estimate_tokens(summary or "") + sum(estimate_tokens(t.question) + estimate_tokens(t.answer) for t in turns)


def needs_summary(summary: str | None, unsummarised: list[TurnRecord], threshold: int) -> bool:
    return bool(unsummarised) and context_tokens(summary, unsummarised) > threshold


def _filters(plan: Any) -> dict[str, list[str]]:
    if isinstance(plan, dict):
        data = plan
    else:
        try:
            data = json.loads(plan) if plan else {}
        except (TypeError, ValueError):
            data = {}
    if not isinstance(data, dict):
        return {}
    return {k: [str(v) for v in (data.get(k) or []) if str(v).strip()] for k in ("entities", "periods")}


def _time(value: Any) -> dt.datetime | None:
    """A stored time, with a time zone (UTC when it names none)."""
    if isinstance(value, str):
        try:
            value = dt.datetime.fromisoformat(value)
        except ValueError:
            return None
    if not isinstance(value, dt.datetime):
        return None
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def turns_from_rows(rows: list[dict[str, Any]]) -> list[TurnRecord]:
    out = []
    for r in rows:
        q = str(r.get("standalone_question") or r.get("question_text") or "").strip()
        if q:
            f = _filters(r.get("plan"))
            domains = [d.strip() for d in str(r.get("domain") or "").split(",") if d.strip()]
            out.append(TurnRecord(turn_index=int(r.get("turn_index") or 0), question=q, answer=str(r.get("answer_start") or ""),
                                  domains=domains, entities=f.get("entities", []), periods=f.get("periods", []),
                                  asked_at=_time(r.get("created_at"))))
    return out


_TURN_TAG = re.compile(r"\[turns?\s+\d+(?:\s*[-,]\s*\d+)*\]", re.IGNORECASE)
_SECTION = re.compile(r"^\s*(?:topic|entities|periods|asked about|key numbers|open threads)\s*:", re.IGNORECASE)


def drop_untagged_figures(summary: str) -> str:
    """Leave out the key numbers that do not name the turn they come from (SUMMARY_PROVENANCE_ENABLED)."""
    kept: list[str] = []
    in_numbers = False
    for line in summary.splitlines():
        if _SECTION.match(line):
            in_numbers = line.strip().lower().startswith("key numbers")
            text = line.split(":", 1)[1]
            if in_numbers and re.search(r"\d", text) and not _TURN_TAG.search(text):
                line = "Key numbers:"
        elif in_numbers and re.search(r"\d", line) and not _TURN_TAG.search(line):
            continue
        kept.append(line)
    # a heading left without any number is dropped too
    return "\n".join(l for i, l in enumerate(kept) if not (l.strip().lower() == "key numbers:" and (
        i + 1 == len(kept) or not kept[i + 1].strip() or _SECTION.match(kept[i + 1])))).strip()


class ConversationSummarizer:
    def __init__(self, llm: ModelHandle, labels: dict[str, str] | None = None, *, provenance: bool = False):
        from ..agents.specialists import load_prompt

        self.llm = llm
        self.labels = labels or {}  # domain -> business name (from the access file)
        self.provenance = provenance
        self.system = load_prompt("summary") + (f"\n\n{load_prompt('summary_provenance')}" if provenance else "")

    async def summarize(self, previous: str | None, turns: list[TurnRecord]) -> str:
        lines = [f"Previous summary:\n{previous.strip() if previous else '(none)'}", "", "Newer turns:"]
        for t in turns:
            topic = ", ".join(self.labels.get(d, d) for d in t.domains) or "general (no company data)"
            lines += [f"[{t.turn_index}] Topic: {topic}", f"[{t.turn_index}] User: {t.question}", f"[{t.turn_index}] Assistant: {t.answer[:ANSWER_CHARS]}", ""]
        result = await call_with_retry(
            lambda: self.llm.complete(self.system, [Message.user("\n".join(lines))], [], SUMMARY_MAX_TOKENS, 0.0)
        )
        text = result.text.strip()
        return drop_untagged_figures(text) if self.provenance else text


def fallback_seed(previous: str | None, turns: list[TurnRecord], limit: int = 5) -> str:
    """Seed for a new conversation when no model summary is available yet: the old summary plus recent questions."""
    parts = [previous.strip()] if previous else []
    recent = [f"- {t.question}" for t in turns[-limit:]]
    if recent:
        parts.append("Recent questions in the previous conversation:\n" + "\n".join(recent))
    return "\n\n".join(parts)
