"""Exact numbers (NUMBER_PLACEHOLDERS_ENABLED): the answer writer names a result cell, `{{r1.2.AMOUNT}}` (result, row counted
from 1, column), and code puts the stored value there. The model never retypes a figure."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from text2sql_kit.tools.run_sql import SqlResult

REF = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
MISSING = "(figure not available)"
_NAMES = frozenset("id ids code codes key year period month quarter day date account number no num entity company ledger journal "
                   "invoice voucher customer supplier vendor".split())


def is_name_column(column: str) -> bool:
    """A column whose numbers name something (a year, a period, an account), so they are not amounts."""
    words = re.findall(r"[a-z]+", column.lower())
    return bool(words) and (words[-1] in _NAMES or words[0] == "fiscal")


def show_value(value: Any, column: str) -> str:
    """5400000.5 -> 5,400,000.50. Numbers that name something are written as they are."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)) or is_name_column(column):
        return str(value)
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return str(value)
    if not number.is_finite():
        return MISSING
    if number == number.to_integral_value():
        return f"{number:,.0f}"
    if abs(number) < 1:
        return f"{number:.4f}".rstrip("0") if abs(number) >= Decimal("0.0001") else f"{number:f}"
    return f"{number:,.2f}"


def _cell(ref: str, results: dict[str, SqlResult]) -> str | None:
    parts = [p.strip() for p in ref.split(".", 2)]
    result = results.get(parts[0])
    if len(parts) != 3 or result is None or not parts[1].isdigit():
        return None
    row = int(parts[1]) - 1
    column = next((i for i, c in enumerate(result.columns) if c.lower() == parts[2].lower()), None)
    if column is None or not 0 <= row < len(result.rows) or result.rows[row][column] is None:
        return None
    return show_value(result.rows[row][column], result.columns[column])


def fill(text: str, results: dict[str, SqlResult]) -> tuple[str, list[str]]:
    """The text with every reference replaced, and the references that point to nothing (left in the text)."""
    unknown: list[str] = []

    def put(m: re.Match[str]) -> str:
        value = _cell(m.group(1), results)
        if value is None:
            unknown.append(m.group(0))
            return m.group(0)
        return value

    return REF.sub(put, text or ""), unknown


def drop_unknown(text: str) -> str:
    return REF.sub(MISSING, text or "")


def rows_with_numbers(result: SqlResult, limit: int) -> list[dict[str, Any]]:
    return [{"row": i, **dict(zip(result.columns, row))} for i, row in enumerate(result.rows[:limit], 1)]
