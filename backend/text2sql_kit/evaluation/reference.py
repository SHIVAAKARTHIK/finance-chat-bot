"""Reference queries: the correct answer is read from the database at the moment the question is asked, so nothing is compared with a
stored number that has gone out of date."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from .scoring import answer_numbers, is_present  # noqa: F401

TOLERANCE_PCT = 0.5
MAX_REFERENCE_NUMBERS = 40
NUMERIC_TYPES = ("int", "decimal", "double", "float", "long", "numeric")
ID_WORDS = ("key", "id", "code", "year", "month", "number", "entity", "company", "account")


class Reference(BaseModel):
    numbers: list[Decimal] = []
    rows: int = 0
    error: str = ""


def _decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value).replace(",", "").strip())
    except Exception:
        return None
    return number if number.is_finite() else None


def result_numbers(columns: list[str], types: list[str], rows: list[list[Any]]) -> list[Decimal]:
    """The measures of a result: numbers in numeric columns, leaving out keys, codes and period numbers."""
    out: list[Decimal] = []
    for i, name in enumerate(columns):
        kind = (types[i] if i < len(types) else "") or ""
        words = name.lower().split("_")
        if kind and not any(t in kind.lower() for t in NUMERIC_TYPES + ("string",)):
            continue
        if any(w in ID_WORDS for w in words) and not any(w in ("count", "total", "amount", "balance") for w in words):
            continue
        out += [n for n in (_decimal(r[i]) for r in rows) if n is not None]
    return out


async def run_reference(deps: Any, user: Any, sql: str) -> Reference:
    """Read-only, catalog tables only, role access and personal-data masking. The join and sum checks are skipped, so a
    reference query is run as written."""
    # imported here, so a project can import this module before it gives the kit its settings
    from ..tools.sql_guard import apply_limit, check_access, check_tables, parse_single_select, pii_masks

    try:
        root = parse_single_select(sql)
        pages = check_tables(root, deps.kb)
        check_access(pages, user)
        masked = set() if user.pii_allowed else pii_masks(root, pages)
        limited, _ = apply_limit(root, deps.settings.sql_row_limit)
        result = await deps.mcp.query(limited.sql(dialect="databricks"), timeout_s=deps.settings.sql_timeout_seconds)
    except Exception as exc:  # a bad reference must not stop the run
        return Reference(error=f"{type(exc).__name__}: {str(exc)[:300]}")
    keep = [i for i, c in enumerate(result.columns) if c.name.lower() not in masked]
    columns = [result.columns[i].name for i in keep]
    types = [result.columns[i].type or "" for i in keep]
    rows = [[r[i] for i in keep] for r in result.rows]
    return Reference(numbers=result_numbers(columns, types, rows)[:MAX_REFERENCE_NUMBERS], rows=len(rows))


def count_found(expected: list[Decimal], got: list[Decimal]) -> int:
    return sum(is_present(e, got, TOLERANCE_PCT) for e in expected)


def compare(reference: Reference | None, got: list[Decimal]) -> tuple[str, str]:
    """(match | partial | differs | no_reference | reference_failed, "3/4" or the reason)."""
    if reference is None:
        return "no_reference", ""
    if reference.error or not reference.numbers:
        return "reference_failed", reference.error or "no numbers in the reference result"
    hits = count_found(reference.numbers, got)
    return ("match" if hits == len(reference.numbers) else "partial" if hits else "differs"), f"{hits}/{len(reference.numbers)}"
