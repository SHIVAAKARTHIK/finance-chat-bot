"""Last clean-up of the text a user reads, done in code so it does not depend on the model:

1. Tool-call markup that a model wrote into a text field (for example `...</answer> <parameter name="how_calculated">...`)
   is cut out; the parts that belong in other fields are moved there.
2. Answers are bullet points: lines that are not already a list item, heading or table row become bullets.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal
from typing import Any

# markup that is only ever a model writing a tool call as text; ordinary "<" and ">" in finance text do not match
_NAMES = r"(?:answer|how_calculated|suggestions|parameter|invoke|function_calls|function_results|result|antml:[\w-]+)"
LEAK_START = re.compile(rf"<\s*/\s*{_NAMES}\s*>|<\s*parameter\s+name\s*=|<\s*invoke\b|<\s*function_calls\b|<\s*antml:", re.I)
TAG = re.compile(rf"<\s*/?\s*{_NAMES}\b[^>]*>", re.I)
PARAM = re.compile(r'<\s*parameter\s+name\s*=\s*"?([\w-]+)"?\s*>(.*?)(?=<\s*/\s*[\w:-]+\s*>|<\s*parameter\s+name|\Z)', re.S | re.I)

BULLETISH = re.compile(r"^(?:[-*+•]\s|\d{1,2}[.)]\s|#{1,6}\s|\||>|```|\*\*[^*]+\*\*:?$)")
SENTENCE_END = re.compile(r"(?<=[a-z0-9%)\"'][.!?])\s+(?=[A-Z])")
LABEL = re.compile(r"^(General knowledge:)\s*(.*)$", re.S)


def strip_tags(text: str) -> str:
    return " ".join(TAG.sub(" ", text or "").split()) if TAG.search(text or "") else (text or "")


def _as_list(value: str) -> list[str]:
    value = value.strip()
    if value.startswith("["):
        try:
            data = json.loads(value)
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except ValueError:
            pass
    return [strip_tags(re.sub(r"^[-*•\d.)\s]+", "", ln)).strip(' "') for ln in value.splitlines() if ln.strip()]


def split_leaked(text: str) -> tuple[str, str, list[str]]:
    """(the text itself, how_calculated that leaked into it, suggestions that leaked into it)."""
    if not text or not LEAK_START.search(text):
        return text or "", "", []
    start = LEAK_START.search(text).start()
    head, tail = text[:start].rstrip(), text[start:]
    params = {name.lower(): value.strip() for name, value in PARAM.findall(tail)}
    if not head.strip() and params.get("answer"):
        head = params["answer"]
    how = strip_tags(params.get("how_calculated", ""))
    return strip_tags(head).strip(), how, _as_list(params.get("suggestions", ""))


def _bullets(line: str) -> list[str]:
    parts = SENTENCE_END.split(line)
    return [f"- {p.strip()}" for p in parts if p.strip()]


def bulletize(text: str) -> str:
    """Every line that is not already a list item, heading, table row or code becomes bullet points."""
    out: list[str] = []
    in_code = False
    for n, line in enumerate((text or "").splitlines()):
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            out.append(line)
        elif in_code or not s or BULLETISH.match(s) or s.endswith(":"):
            out.append(line)
        else:
            label = LABEL.match(s) if not any(out) else None
            if label:  # keep the "General knowledge:" label on its own line, then the points
                out.append(label.group(1))
                s = label.group(2).strip()
                if s:
                    out.extend(_bullets(s))
            else:
                out.extend(_bullets(s))
    tight: list[str] = []  # no blank line between two bullets
    for i, line in enumerate(out):
        if not line.strip():
            prev = next((x for x in reversed(tight) if x.strip()), "")
            nxt = next((x for x in out[i + 1:] if x.strip()), "")
            if prev.startswith("- ") and nxt.startswith("- "):
                continue
        tight.append(line)
    return "\n".join(tight).strip()


def tidy_envelope(env: Any) -> None:
    """Repair leaked markup in every text field of the answer, then put answered text into bullet points."""
    head, how, sugg = split_leaked(env.answer)
    env.answer = head
    if how and not env.how_calculated:
        env.how_calculated = how
    if sugg and not env.suggestions:
        env.suggestions = sugg
    head, _, extra = split_leaked(env.how_calculated)
    env.how_calculated = head
    if extra and not env.suggestions:
        env.suggestions = extra
    env.suggestions = [s for s in (strip_tags(split_leaked(s)[0]) for s in env.suggestions) if s][:3]
    env.notices = [s for s in (strip_tags(split_leaked(n)[0]) for n in env.notices) if s]
    env.options = [s for s in (strip_tags(split_leaked(o)[0]) for o in env.options) if s]
    if env.status in ("answered", "partial") and not env.options:
        env.answer = bulletize(env.answer)


# ---------------------------------------------------------------------------------------------------- number format

_SCALE = {"thousand": 1_000, "k": 1_000, "million": 1_000_000, "mn": 1_000_000, "m": 1_000_000,
          "billion": 1_000_000_000, "bn": 1_000_000_000}
_AMOUNT = re.compile(
    r"(?<![\w.,/-])(?P<cur>[$€£₹])?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s?(?P<scale>million|billion|thousand|mn|bn)\b|(?P<scale1>[mk])\b)?(?![\w%]|[-/]\d|\.\d|,\d)",
    re.I,
)
_DAYS = re.compile(r"(?<![\w.,/-])(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?days?\b", re.I)
_YEARS_DUP = re.compile(r"(?P<y>\d+(?:\.\d+)?) years?(?P<old> old)? \((?P=y) years?\)")
DAYS_PER_YEAR = Decimal("365.25")
MIN_DAYS_FOR_YEARS = 730  # two years or more


_ID_WORDS = frozenset("account accounts acct code codes entity entities id ids no number numbers invoice invoices journal po order "
                      "ledger customer vendor supplier period posting".split())


def _grouped(raw: str, value: Decimal, scaled: bool) -> str:
    """12345678.5 -> 12,345,678.5. A scaled figure keeps at most two decimals; others keep what was written (minus .00)."""
    if scaled:
        text = f"{value.quantize(Decimal('0.01')):,.2f}" if value != value.to_integral() else f"{value:,.0f}"
    else:
        whole, _, frac = raw.replace(",", "").partition(".")
        text = f"{int(whole):,}" + (("." + frac) if frac.strip("0") else "")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _amount(m: re.Match) -> str:
    raw, cur = m.group("num"), m.group("cur") or ""
    scale = (m.group("scale") or m.group("scale1") or "").lower()
    value = Decimal(raw.replace(",", ""))
    if scale:
        return cur + _grouped(raw, value * _SCALE[scale], True)
    if not cur:
        before = re.findall(r"[A-Za-z#]+", m.string[max(0, m.start() - 20): m.start()])
        if value < 1000 or (before and before[-1].lower() in _ID_WORDS):
            return m.group(0)  # small numbers, and numbers that name something (account 109010, entity 10001)
        if "," not in raw and "." not in raw and 1900 <= value <= 2100:
            return m.group(0)  # a year
    return cur + _grouped(raw, value, False)


def _years(m: re.Match) -> str:
    days = Decimal(m.group("num").replace(",", ""))
    if days < MIN_DAYS_FOR_YEARS:
        return m.group(0)
    years = (days / DAYS_PER_YEAR).quantize(Decimal("0.1"))
    text = f"{years:f}".rstrip("0").rstrip(".") if years != years.to_integral() else f"{years:.0f}"
    return f"{text} year" + ("" if text == "1" else "s")


def standardise_numbers(text: str) -> str:
    """One format for amounts: 540000, 540k and 0.54 million all become 540,000; 5.4M becomes 5,400,000. Periods of a year or
    more written in days become years ("14,235 days" -> "39 years"). Years, codes, percentages and small numbers are left."""
    if not text:
        return text
    text = _DAYS.sub(_years, text)
    text = _YEARS_DUP.sub(lambda m: m.group(0).split(" (")[0], text)
    return _AMOUNT.sub(_amount, text)


def standardise_envelope(env: Any) -> None:
    """Applied to answers only (fixed company replies and the could-not-answer texts stay exactly as written)."""
    if env.status not in ("answered", "partial"):
        return
    env.answer = standardise_numbers(env.answer)
    env.how_calculated = standardise_numbers(env.how_calculated)
    env.suggestions = [standardise_numbers(s) for s in env.suggestions]
