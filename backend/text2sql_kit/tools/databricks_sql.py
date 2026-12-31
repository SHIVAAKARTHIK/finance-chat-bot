"""A small pool of databricks-sql-connector connections."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable

Statement = tuple[str, dict[str, Any]]


# ---------------------------------------------------------------- databricks-sql-connector executor

class _ExpectedNotices(logging.Filter):
    """Two notices of databricks-sql-connector describe our normal setup, so they are INFO here and not warnings:
    - it tries to swap every Entra token for a Databricks token; when that is not set up it uses the Entra token, which works
      (a token that does not work still fails, with its own error);
    - pyarrow is not installed: only needed for very large results.
    Each is logged once."""

    NOTICES = ("Token exchange failed, using external token", "pyarrow is not installed by default")

    def __init__(self) -> None:
        super().__init__()
        self.seen: set[str] = set()

    def filter(self, record: logging.LogRecord) -> bool:
        notice = next((n for n in self.NOTICES if n in record.getMessage()), None)
        if notice is None:
            return True
        if notice in self.seen:
            return False
        self.seen.add(notice)
        record.levelno, record.levelname = logging.INFO, "INFO"
        return True


for _name in ("databricks.sql.auth.token_federation", "databricks.sql.client"):
    if not any(isinstance(f, _ExpectedNotices) for f in logging.getLogger(_name).filters):
        logging.getLogger(_name).addFilter(_ExpectedNotices())


POOL_SIZE = 4  # connections kept open for reuse (aiops reads and background writes)
MAX_CONNECTION_AGE_S = 45 * 60  # reopen well before the service-principal token (about 1 hour) expires


class DatabricksSqlExecutor:
    """Runs statements with databricks-sql-connector on a small pool of reused connections. Opening a connection costs
    seconds, so it is done once and reused instead of once per query. A pooled connection is reopened when the token
    changes (the token provider refreshes it before expiry) or when it is older than MAX_CONNECTION_AGE_S; a reused
    connection that fails is closed and the work is retried once on a fresh one. Each connection is used by one thread
    at a time. Blocking calls run in a worker thread."""

    def __init__(self, server_hostname: str, http_path: str, token: Callable[[], Any], *, connect: Callable[..., Any] | None = None,
                 pool_size: int = POOL_SIZE, max_age_s: float = MAX_CONNECTION_AGE_S, clock: Callable[[], float] = time.monotonic):
        self.server_hostname = server_hostname
        self.http_path = http_path
        self._token = token  # async () -> str
        self._connect = connect
        self._pool_size = pool_size
        self._max_age_s = max_age_s
        self._clock = clock
        self._idle: list[tuple[Any, str, float]] = []  # (connection, token it was opened with, opened at)
        self._slots: asyncio.Semaphore | None = None

    def _connection(self, token: str) -> Any:
        if self._connect is not None:
            return self._connect(server_hostname=self.server_hostname, http_path=self.http_path, access_token=token)
        from databricks import sql

        return sql.connect(server_hostname=self.server_hostname, http_path=self.http_path, access_token=token)

    @staticmethod
    def _close(conn: Any) -> None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001 - closing a dead connection may fail; nothing to do
            pass

    def _take_idle(self, token: str) -> tuple[Any, str, float] | None:
        """A pooled connection opened with the current token and not too old; stale ones are closed."""
        now = self._clock()
        while self._idle:
            conn, tok, opened = self._idle.pop()
            if tok == token and now - opened < self._max_age_s:
                return conn, tok, opened
            self._close(conn)
        return None

    async def _with_connection(self, work: Callable[[Any], Any]) -> Any:
        if self._slots is None:
            self._slots = asyncio.Semaphore(self._pool_size)
        token = await self._token()
        async with self._slots:
            entry = self._take_idle(token)
            reused = entry is not None
            while True:
                if entry is None:
                    entry = (await asyncio.to_thread(self._connection, token), token, self._clock())
                try:
                    result = await asyncio.to_thread(work, entry[0])
                except Exception:
                    self._close(entry[0])
                    if reused:  # a pooled connection may have gone stale: retry once on a fresh one
                        entry, reused = None, False
                        continue
                    raise
                self._idle.append(entry)
                return result

    async def execute(self, statements: list[Statement]) -> None:
        def run(conn: Any) -> None:
            with conn.cursor() as cur:
                for sql_text, params in statements:
                    cur.execute(sql_text, params or None)

        await self._with_connection(run)

    async def query(self, sql_text: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        def run(conn: Any) -> list[dict[str, Any]]:
            with conn.cursor() as cur:
                cur.execute(sql_text, params or None)
                cols = [d[0] for d in cur.description or []]
                return [dict(zip(cols, r)) for r in cur.fetchall()]

        return await self._with_connection(run)

    async def query_typed(self, sql_text: str) -> tuple[list[tuple[str, Any]], list[list[Any]]]:
        """Like `query`, but returns ((column name, driver type), rows) so callers can keep the column types."""
        def run(conn: Any) -> tuple[list[tuple[str, Any]], list[list[Any]]]:
            with conn.cursor() as cur:
                cur.execute(sql_text)
                cols = [(d[0], d[1] if len(d) > 1 else "string") for d in cur.description or []]
                return cols, [list(r) for r in cur.fetchall()]

        return await self._with_connection(run)

    async def aclose(self) -> None:
        """Close the pooled connections (app shutdown)."""
        idle, self._idle = self._idle, []
        for conn, _, _ in idle:
            await asyncio.to_thread(self._close, conn)
