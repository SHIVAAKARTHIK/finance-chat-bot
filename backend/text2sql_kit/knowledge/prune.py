"""Wide tables: details only for the columns that matter to the question, names only for the others (PRUNE_COLUMNS_ENABLED).

A column is never hidden: its name stays on the page, and describe_table with detail='full' shows everything."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .models import TablePage
from .search import tokenize

if TYPE_CHECKING:
    from .loader import Knowledge

KEEP_AT_LEAST = 40  # columns shown in detail, also when the question matches fewer
_ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|")


def matching_columns(page: TablePage, question: str) -> list[str]:
    """Columns whose name, meaning or synonyms use words of the question, best match first."""
    asked = set(tokenize(question))
    scored = []
    for order, c in enumerate(page.columns):
        named = len(asked & set(tokenize(" ".join([c.name, *c.synonyms]))))
        score = 2 * named + len(asked & set(tokenize(c.meaning)))
        if score:
            scored.append((-score, order, c.name))
    return [name for _, _, name in sorted(scored)]


def needed_columns(kb: "Knowledge", page: TablePage) -> set[str]:
    """Columns every query on the table may need: keys, periods, joins, and what its own rules and notes speak of."""
    m = page.meta
    names = {*m.primary_key, *m.period_columns, *m.no_sum_columns, *m.totals_need, *([m.entity_column] if m.entity_column else [])}
    for j in kb.joins:
        if j.status == "approved" and page.id in (j.from_, j.to):
            names |= {pair[0 if j.from_ == page.id else 1] for pair in j.keys}
    around = re.sub(r"(?ms)^## (?:Columns|Empty columns|Values)\b.*?(?=^## |\Z)", "", page.body)
    words = set(re.findall(r"\w+", " ".join([around, *(i.note for i in m.known_issues)])))
    return {n.upper() for n in names} | {c.name.upper() for c in page.columns if c.name in words}


def prune_columns(kb: "Knowledge", page: TablePage, body: str, question: str) -> str:
    """`body` (the page or a part of it) with the detail rows of the other columns replaced by a list of their names."""
    if not kb.prune_from or len(page.columns) < kb.prune_from or not question.strip():
        return body
    section = re.search(r"(?ms)^## Columns\b.*?(?=^## |\Z)", body)
    if section is None:
        return body
    keep = needed_columns(kb, page) | {n.upper() for n in matching_columns(page, question)}
    for c in sorted(page.columns, key=lambda c: not c.meaning):  # described ones first
        if len(keep) >= KEEP_AT_LEAST:
            break
        keep.add(c.name.upper())
    rows, others = [], []
    for line in section.group(0).rstrip().splitlines():
        cell = _ROW.match(line)
        if cell and cell.group(1).upper() not in keep:
            others.append(cell.group(1))
        else:
            rows.append(line)
    if not others:
        return body
    note = f"\n\nOther columns, names only (describe_table with detail='full' shows their details): {', '.join(others)}\n\n"
    return body[:section.start()] + "\n".join(rows) + note + body[section.end():]
