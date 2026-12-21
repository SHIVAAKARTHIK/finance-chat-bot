"""Query results without contact details, credentials and storage paths, whatever the table pages say."""
from __future__ import annotations

import re
from typing import Any

from .patterns import EMAIL, PATH, PHONE, REMOVED, SECRET

PHONE_COLUMN = re.compile(r"phone|mobile|telephone", re.I)


def clean_cell(value: Any, column: str = "") -> Any:
    """One value returned by a query: contact details, credentials and storage paths are removed. Table and model
    names stay (they can be real data, for example in pipeline logs)."""
    if not isinstance(value, str) or not value:
        return value
    if PHONE_COLUMN.search(column or ""):
        return REMOVED
    for pattern in (SECRET, EMAIL, PHONE, PATH):
        value = pattern.sub(REMOVED, value)
    return value


def clean_rows(columns: list[str], rows: list[list[Any]]) -> int:
    """Clean query rows in place; returns how many values changed."""
    changed = 0
    for row in rows:
        for i, value in enumerate(row):
            clean = clean_cell(value, columns[i] if i < len(columns) else "")
            if clean != value:
                row[i] = clean
                changed += 1
    return changed
