"""Data as of (DATA_AS_OF_ENABLED): when the tables behind an answer were last written, read from Delta's own record."""
from __future__ import annotations

import asyncio
import datetime as dt
import re
from typing import Any

from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.tools.deps import TTLCache

_NAME = re.compile(r"[\w-]+(\.[\w-]+){2}")
WAIT_SECONDS = 3.0  # an answer never waits longer; the lookup goes on and serves the next one


def _date(value: Any) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


class Freshness:
    def __init__(self, client: Any, kb: Knowledge, ttl_s: float, *, wait_s: float = WAIT_SECONDS):
        self.client, self.kb, self.wait_s = client, kb, wait_s
        self.known = TTLCache(ttl_s)
        self.running: dict[str, asyncio.Task[dt.date | None]] = {}

    def _stored_tables(self, name: str) -> list[str]:
        """A view has no write time of its own: the tables it is built from, or itself when they are not known."""
        page = self.kb.resolve_table(name)
        if page is None or page.meta.type != "view":
            return [name]
        sources = [self.kb.resolve_table(s) for s in page.meta.built_from]
        return [p.meta.fqn for p in sources if p is not None] if sources and all(sources) else [name]

    async def _read(self, table: str) -> dt.date | None:
        found = None
        try:
            result = await self.client.query(f"DESCRIBE DETAIL {table}", timeout_s=30.0)
            at = next((i for i, c in enumerate(result.columns) if c.name.lower() == "lastmodified"), None)
            found = _date(result.rows[0][at]) if at is not None and result.rows else None
        except Exception:  # a date is an extra: without it the answer simply shows none
            pass
        self.known.set(table, (found,))
        self.running.pop(table, None)
        return found

    async def _one(self, table: str) -> dt.date | None:
        if (hit := self.known.get(table)) is not None:
            return hit[0]
        if table not in self.running:
            self.running[table] = asyncio.create_task(self._read(table))
        return await asyncio.shield(self.running[table])

    async def as_of(self, tables: list[str]) -> dt.date | None:
        """The oldest last write of these tables. None when one of them is not known: half a date would mislead."""
        names = list(dict.fromkeys(s for t in tables for s in self._stored_tables(t)))
        if not names or not all(_NAME.fullmatch(n) for n in names):
            return None
        try:
            dates = await asyncio.wait_for(asyncio.gather(*(self._one(n) for n in names)), self.wait_s)
        except (TimeoutError, asyncio.TimeoutError):
            return None
        return min(dates) if all(dates) else None
