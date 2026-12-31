"""Follow-ups that change one detail, worked out in code (TOPIC_FOLLOWUPS_ENABLED).

"What is the total for UK07 in Oct 26?" then "and for Feb 25?" becomes the first question with the new period. The same for the
company. Done only when there is one way to read it: the last answer used data, the message names nothing but one period or one stored
company, and the last question names exactly one of that kind (or none, for a company or period to add). Anything else returns None and the
lead agent rewrites the question as before."""
from __future__ import annotations

import re

from text2sql_kit.access.rbac import UserAccess
from text2sql_kit.runtime.tools import ToolError
from text2sql_kit.tools.deps import DataDeps
from text2sql_kit.tools.resolve import entity_score, resolve_entity
from text2sql_kit.tracing.databricks import called_by
from ..memory.user_memory import asks_all_entities
from ..pack import get_pack

ENTITY = get_pack().entity
SURE = 0.85  # how closely the words must match a stored company
MAX_WORDS = 8

_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
PERIOD = re.compile("|".join((
    rf"\b{_MONTH}\.?\s*'?(?:20\d\d|\d\d)\b",
    r"\bq[1-4]\s*'?(?:20\d\d|\d\d)\b", r"\b20\d\d\s*q[1-4]\b",
    r"\bfy\s*'?(?:20\d\d|\d\d)\s*[-/ ]?\s*p(?:eriod)?\s*\d{1,2}\b", r"\bp(?:eriod)?\s*\d{1,2}\s*(?:of\s*)?(?:fy)?\s*'?(?:20\d\d|\d\d)\b",
    r"\bfy\s*'?(?:20\d\d|\d\d)\b",
    r"\b20\d\d-\d{1,2}\b", r"\b\d{1,2}/20\d\d\b",
    r"\b(?:last|previous|prior|this)\s+(?:month|quarter|year)\b", r"\b(?:latest|current)\s+period\b", r"\byear\s+to\s+date\b", r"\bytd\b",
    r"\b20\d\d\b",
)), re.I)
# a month without its year, a single day, a range or a comparison: more than one detail can be meant
_NOT_ONE_PERIOD = re.compile(rf"\b(?:since|from|until|till|between|before|after|through|versus|vs|compar\w+|trend|{_MONTH}(?!\w|\.?\s*'?\d))\b", re.I)
_LEAD = re.compile(r"^(?:(?:ok(?:ay)?|and|so|now|then|please|what|how|about|the|same|thing|again|but|show|me|give|it|for|in|at|of|with)\b[\s,]*)*", re.I)
_TAIL = re.compile(r"(?:[\s,]*\b(?:please|instead|then|now|too|as\s+well)\b)*[\s?.!]*$", re.I)


def _detail(message: str) -> str:
    """The message without the words that only lead to its detail."""
    text = message.strip()
    text = text[_LEAD.match(text).end():]  # type: ignore[union-attr]
    return _TAIL.sub("", text).strip(" ,'\"")


def _append(question: str, words: str) -> str:
    end = re.search(r"[\s?.!]*$", question)
    return f"{question[:end.start()]} {words}{question[end.start():].strip()}"  # type: ignore[union-attr]


def change_period(previous: str, detail: str) -> str | None:
    if not PERIOD.fullmatch(detail) or _NOT_ONE_PERIOD.search(previous):
        return None
    found = list(PERIOD.finditer(previous))
    if len(found) > 1:
        return None
    relative = re.match(r"(?:last|previous|prior|this|latest|current|year|ytd)\b", detail, re.I)
    if not found:
        return _append(previous, detail if relative else f"for {detail}")
    at = found[0]
    if at.group(0).isdigit() and not re.search(r"\b(?:in|for|of|during|year|calendar)\s+$", previous[:at.start()], re.I):
        return None  # "top 2000", "above 2010": a count or an amount, not a year
    if re.search(r"\d(?:st|nd|rd|th)?[\s\-/]*$", previous[:at.start()], re.I) or re.match(r"\s*[-/]\s*\d", previous[at.end():]):
        return None  # part of a full date
    if relative and not re.match(r"last|previous|prior|this|latest|current|year|ytd", at.group(0), re.I):
        return None  # "in Feb 25" with "last month" in its place reads wrong, and may be counted from another date
    return previous[:at.start()] + detail + previous[at.end():]


def _named_spans(question: str, stored: list[str]) -> list[tuple[int, int]]:
    """Where the question names one of the stored companies, overlapping places merged."""
    words = list(re.finditer(r"\w+", question))
    parts = [(v, set(re.findall(r"\w+", v.lower()))) for v in stored]
    spans: list[tuple[int, int]] = []
    for i in range(len(words)):
        for j in range(i, min(i + 8, len(words))):
            start, end = words[i].start(), words[j].end()
            text = question[start:end]
            if text.isdigit() and not re.search(rf"\b(?:for|company|entity|{re.escape(ENTITY.one)})\s+$", question[:start], re.I):
                continue  # "top 100" names no company
            named = {w.group().lower() for w in words[i:j + 1]}  # a longer text around the name is not the name
            if any(named <= of_value and entity_score(text, v) >= SURE for v, of_value in parts):
                spans.append((start, end))
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


async def _is_company(deps: DataDeps, access: UserAccess, previous: str, detail: str) -> bool:
    tables = deps.kb.candidate_tables(previous, access.domains, k=1)
    if not tables:
        return False
    try:
        with called_by("followup:resolve_entity"):
            found = await resolve_entity(deps, access, detail, tables[0])
    except ToolError:
        return False
    return bool(found["matches"]) and found["matches"][0]["score"] >= SURE and not found.get("ambiguous")


async def change_one_detail(deps: DataDeps, access: UserAccess, message: str, previous: str, companies: list[str]) -> str | None:
    """The full question, or None. `companies`: the stored companies the last answer was limited to."""
    if len(message.split()) > MAX_WORDS or asks_all_entities(message):
        return None
    detail = _detail(message)
    if not detail:
        return None
    if PERIOD.fullmatch(detail):
        return change_period(previous, detail)
    if PERIOD.search(detail) or not await _is_company(deps, access, previous, detail):
        return None
    if any(entity_score(detail, c) >= SURE for c in companies):
        return None  # the same company again: something else is meant
    if not companies:
        return None if asks_all_entities(previous) else _append(previous, f"for {ENTITY.one} {detail}")
    spans = _named_spans(previous, companies)
    if len(spans) != 1:
        return None
    return previous[:spans[0][0]] + detail + previous[spans[0][1]:]
