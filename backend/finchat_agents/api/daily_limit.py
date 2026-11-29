"""The optional limit on how many questions one user may ask in any 24 hours (DAILY_QUESTION_LIMIT, 0 = off).

A user's questions are the rows of finance_chat_messages (read only), so the count holds across restarts and several app
servers. Questions accepted here are also remembered by id, because their rows are written in the background and may not
be visible yet. If the history cannot be read, the limit counts what this process has seen: a storage problem never
blocks every user.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable

log = logging.getLogger(__name__)

WINDOW_S = 24 * 3600


def daily_limit_text(limit: int) -> str:
    return (f"You have reached the limit of {limit} questions in 24 hours. Please try again later, or ask your "
            "administrator if you need more.")


class DailyLimit:
    def __init__(self, limit: int, store: Any = None, *, timeout_s: float = 5.0, clock: Callable[[], float] = time.time):
        self.limit = limit
        self.store = store
        self.timeout_s = timeout_s
        self.clock = clock
        self._accepted: dict[str, dict[str, float]] = {}  # user -> {message id: when}

    async def _stored(self, user_id: str) -> set[str]:
        if self.store is None:
            return set()
        sql = (f"SELECT message_id FROM {self.store.fqn('finance_chat_messages')} WHERE user_id = :uid "
               f"AND created_at >= current_timestamp() - INTERVAL 24 HOURS LIMIT {int(self.limit)}")
        try:
            rows = await asyncio.wait_for(self.store.executor.query(sql, {"uid": user_id}), self.timeout_s)
        except Exception as exc:  # noqa: BLE001
            log.warning("daily limit: could not read the question history (%s)", type(exc).__name__)
            return set()
        return {str(r["message_id"]) for r in rows}

    async def accept(self, user_id: str, message_id: str) -> bool:
        """True (and counted) when the user may ask one more question."""
        if self.limit <= 0:
            return True
        stored = await self._stored(user_id)
        # no await from here on, so two questions arriving together cannot both take the last place
        now = self.clock()
        recent = {m: t for m, t in self._accepted.get(user_id, {}).items() if now - t < WINDOW_S}
        self._accepted[user_id] = recent
        if len(stored | recent.keys()) >= self.limit:
            return False
        recent[message_id] = now
        return True
