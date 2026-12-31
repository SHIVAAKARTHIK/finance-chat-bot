"""The index of stored values: which text values each described column holds (VALUE_INDEX_FILE).

It is a file built by a scheduled job (tools/build_values.py), so a question needs no extra query. It holds data, not knowledge:
never commit it. Personal-data columns are never in it, and values are only used for tables the user may see.

    {"built": "...", "catalog": "...", "tables": {"<table id>": {"<COLUMN>": ["value", ...]}}}

A column is listed only when ALL its values are in the file, so a value that is missing there did not exist at build time."""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from .loader import Knowledge

log = logging.getLogger(__name__)

MAX_HITS = 8
_TOO_COMMON = {"yes", "no", "true", "false", "none", "null", "other", "unknown", "all", "total", "na"}


def norm_words(text: str) -> tuple[str, ...]:
    """Lowercase words without punctuation or leading zeros (UK03 = uk3)."""
    t = re.sub(r"[^a-z0-9]+", " ", str(text).lower())
    t = re.sub(r"(?<=[a-z])0+(?=\d)", "", t)
    return tuple(re.sub(r"\b0+(\d)", r"\1", t).split())


class ValueIndex:
    def __init__(self, path: Path, *, catalog: str, reload_s: float = 3600.0, clock: Callable[[], float] = time.monotonic):
        self.path, self.catalog, self.reload_s, self.clock = path, catalog, reload_s, clock
        self._tables: dict[str, dict[str, list[str]]] = {}
        self._first: dict[str, list[tuple[tuple[str, ...], str, str, str]]] = {}  # first word -> (words, table, column, value)
        self._stamp: tuple[int, int] | None = None
        self._next = float("-inf")
        self._warned = False

    def _refresh(self) -> None:
        now = self.clock()
        if now < self._next:
            return
        self._next = now + self.reload_s
        try:
            stat = self.path.stat()
            stamp = (stat.st_mtime_ns, stat.st_size)
            if stamp == self._stamp:
                return
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data["catalog"] != self.catalog:
                raise ValueError("it was built for another catalog")
            tables = {str(t): {str(c).upper(): [str(v) for v in values] for c, values in columns.items()}
                      for t, columns in data["tables"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:  # what was read before stays in use
            if not self._warned:
                log.warning("value index not usable (%s): stored values are not checked", type(exc).__name__ if isinstance(exc, OSError) else exc)
            self._warned = True
            return
        self._tables, self._stamp, self._warned = tables, stamp, False
        self._first = {}
        for table, columns in tables.items():
            for column, values in columns.items():
                for value in values:
                    words = norm_words(value)
                    joined = "".join(words)
                    # "top 10" names no value: short numbers are left out
                    if len(joined) > (2 if joined.isdigit() else 1) and " ".join(words) not in _TOO_COMMON:
                        self._first.setdefault(words[0], []).append((words, table, column, value))

    def values(self, table: str, column: str) -> list[str] | None:
        """Every stored value of the column, or None when that is not known."""
        self._refresh()
        return self._tables.get(table, {}).get(column.upper())

    def find(self, text: str, tables: set[str], limit: int = MAX_HITS) -> list[dict[str, Any]]:
        """Stored values of `tables` that the text names word for word, longest first. A value inside a longer one that was
        found at the same place is left out. Each value comes with all the columns that hold it."""
        self._refresh()
        asked = norm_words(text)
        found: dict[tuple[str, ...], tuple[set[int], dict[tuple[str, str], str]]] = {}
        for i, word in enumerate(asked):
            for words, table, column, value in self._first.get(word, ()):
                if table in tables and asked[i:i + len(words)] == words:
                    at, where = found.setdefault(words, (set(), {}))
                    at.update(range(i, i + len(words)))
                    where.setdefault((table, column), value)
        kept = [(w, where) for w, (at, where) in found.items()
                if not any(len(o) > len(w) and at <= oat for o, (oat, _) in found.items())]
        kept.sort(key=lambda k: (-len(k[0]), k[0]))
        return [{"table": t, "column": c, "value": v} for _, where in kept for (t, c), v in sorted(where.items())][:limit]


def tables_near(kb: "Knowledge", tables: list[str], allowed: list[str] | None) -> set[str]:
    """The tables and the lookup tables joined to them, as far as the user may query them."""
    near = set(tables)
    for j in kb.joins:
        for a, b in ((j.from_, j.to), (j.to, j.from_)):
            if j.status == "approved" and a in tables and b in kb.tables and kb.tables[b].meta.type == "dim":
                near.add(b)
    return near & kb.searchable(allowed)


def value_hints(kb: "Knowledge", text: str, tables: list[str], allowed: list[str] | None) -> list[str]:
    """One line per stored value the text names, for the SQL writer. Empty when RESOLVE_VALUES_ENABLED is off."""
    if kb.values is None or not kb.resolve_values:
        return []
    return [f"{kb.tables[h['table']].meta.fqn}.{h['column']} holds '{h['value']}'"
            for h in kb.values.find(text, tables_near(kb, tables, allowed))]
