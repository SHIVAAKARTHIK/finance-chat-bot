"""User memory: frequent entities and periods from the user's last 30 answered questions.

Stored for each user; it never changes an answer. No company is ever assumed: a question that names none covers all
companies. An answer limited to a company the question did not name (one carried over in the chat, for example) says so,
and the user can ask for all companies. Only companies the user named count towards the stored habit.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field

from ..pack import get_pack

WINDOW = 30
HABIT_MIN_COUNT = 5  # asked at least this often in the window ...
HABIT_MIN_SHARE = 0.6  # ... and in at least this share of the questions that named an entity
NAMED_SCORE = 0.7  # how closely the question must match a company value for the user to have named it

ENTITY = get_pack().entity
_COMPANIES = rf"(?:legal\s+)?(?:compan(?:y|ies)|entit(?:y|ies)|{re.escape(ENTITY.one)}|{re.escape(ENTITY.many)})"
_ALL_ENTITIES = re.compile("|".join((
    rf"\b(?:all|every|each|any)\s+(?:of\s+)?(?:(?:the|our)\s+)?{_COMPANIES}\b",
    rf"\bacross\s+(?:the\s+)?{_COMPANIES}\b",
    # "ignore that filter", "remove the company filter", "ignore the 100 filter" (not "remove the status filter")
    r"\b(?:ignore|remove|drop|clear|without)\s+(?:that|the|this|your|any)\s+"
    rf"(?:(?:default|assumed|company|entity|{re.escape(ENTITY.one)}|legal\s+entity|\S*\d\S*)\s+)?(?:filter|assumption|default)\b",
    rf"\b(?:ignore|remove|drop|forget)\s+(?:the\s+)?{_COMPANIES}\s+\S*\d\S*",
    rf"\bnot\s+(?:just|only)\s+(?:for\s+)?(?:{_COMPANIES}\s+)?\S*\d",
    r"\b(?:entire|whole)\s+(?:thing|group|data)\b",
    r"\bfor\s+everything\b",
    r"^\W*(?:please\s+)?(?:ignore\s+(?:that|this|it)|show\s+(?:me\s+)?everything)\W*$",
)), re.IGNORECASE)

ALL_ENTITIES_HINT = (f"The user asks for all {ENTITY.many}: use no {ENTITY.one} filter, including one assumed or used earlier in this "
                     f"conversation, and write 'for all {ENTITY.many}' into the standalone question.")


def asks_all_entities(text: str) -> bool:
    """The user wants every company, or wants a company limit removed. Erring towards yes only drops an assumption."""
    return bool(_ALL_ENTITIES.search(text or ""))


class UserMemory(BaseModel):
    user_id: str
    frequent_entities: list[dict[str, Any]] = Field(default_factory=list)  # [{"entity": "...", "count": n}]
    default_entity: str | None = None
    default_period: str | None = None
    recent_window_size: int = WINDOW


def build_memory(user_id: str, plans: list[Any], window: int = WINDOW) -> UserMemory:
    """`plans`: the `plan` JSON of the user's last answered questions (newest first)."""
    entity_counts: Counter[str] = Counter()
    period_counts: Counter[str] = Counter()
    with_entity = with_period = 0
    for raw in plans[:window]:
        try:
            plan = json.loads(raw) if isinstance(raw, str) else (raw or {})
        except ValueError:
            continue
        added = {str(e).strip() for e in plan.get("assumed_entities", [])}  # not named by the user: no habit from these
        ents = {str(e).strip() for e in plan.get("entities", []) if str(e).strip()} - added
        pers = {str(p).strip() for p in plan.get("periods", []) if str(p).strip()}
        if ents:
            with_entity += 1
            entity_counts.update(ents)
        if pers:
            with_period += 1
            period_counts.update(pers)

    def habit(counts: Counter[str], total: int) -> str | None:
        if not counts:
            return None
        value, n = counts.most_common(1)[0]
        return value if n >= HABIT_MIN_COUNT and n / max(total, 1) >= HABIT_MIN_SHARE else None

    return UserMemory(
        user_id=user_id,
        frequent_entities=[{"entity": e, "count": n} for e, n in entity_counts.most_common(5)],
        default_entity=habit(entity_counts, with_entity),
        default_period=habit(period_counts, with_period),
        recent_window_size=window,
    )


def unnamed_entities(used_entities: list[str], question: str) -> list[str]:
    """The companies an answer was limited to that the user's question does not name."""
    from text2sql_kit.tools.resolve import entity_score

    return [e for e in used_entities if entity_score(question, e) < NAMED_SCORE]


def company_scope_notice(used_entities: list[str], question: str) -> str | None:
    """Fixed wording, added in code when an answer is limited to a company and the question names none of the ones used:
    the user must see the limit and know how to remove it. None when the user named one."""
    unnamed = unnamed_entities(used_entities, question)
    if not unnamed or len(unnamed) < len(used_entities):
        return None
    return (f'This answer covers only {ENTITY.one} {", ".join(unnamed[:5])}. '
            f'Say "show all {ENTITY.many}" to see all of them.')


def memory_row(mem: UserMemory, now: Any) -> dict[str, Any]:
    return {
        "user_id": mem.user_id,
        "frequent_kpis": None,
        "frequent_entities": json.dumps(mem.frequent_entities),
        "default_entity": mem.default_entity,
        "default_period": mem.default_period,
        "recent_window_size": mem.recent_window_size,
        "updated_at": now,
    }
