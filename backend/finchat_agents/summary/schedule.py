"""The daily start of the summary job, inside the app (SUMMARY_SCHEDULE_ENABLED, off by default).

Every instance and worker of the app runs this loop, and restarts are normal, so the plan lives in finance_chat_summary_runs and
not in memory: a day has at most three numbered attempts, each with a run id that every instance works out the same way.
Whoever adds that row first does the run; the others see it and leave it alone.

- The app was down at the set time: the run starts as soon as the app is up again, on the same day.
- A failed run, or one whose app was stopped, is tried again. A partial run is not: its failed areas keep their older cards.
- Runs started by hand (`python -m finchat_agents.summary.run`) do not count.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid
from typing import Any, Awaitable, Callable, Literal
from zoneinfo import ZoneInfo

from ..storage.summary_store import SummaryStore, SummaryTablesMissing

log = logging.getLogger(__name__)

ATTEMPTS = 3  # per day
RETRY = dt.timedelta(minutes=30)
STALE = dt.timedelta(hours=2)  # still "running" after this: the app was stopped in the middle (a run may take 30 minutes)
LONGEST_SLEEP = dt.timedelta(hours=1)  # look at the clock again at least this often
STOP_SECONDS = 20.0  # how long a stopping app waits for the run to be marked as failed

RunJob = Callable[[str, dt.date], Awaitable[str]]  # (run id, day) -> status of the run


def attempt_id(day: dt.date, attempt: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"summary-schedule/{day.isoformat()}/{attempt}"))


class SummarySchedule:
    def __init__(self, store: SummaryStore, run_job: RunJob, *, at: dt.time, tz: ZoneInfo,
                 clock: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.timezone.utc),
                 sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep):
        self.store, self.run_job, self.at, self.tz = store, run_job, at, tz
        self.clock, self.sleep = clock, sleep
        self.owner = str(uuid.uuid4())  # this process
        self._task: asyncio.Task | None = None

    async def run_day(self, day: dt.date) -> Literal["done", "later"]:
        """Do the run of `day` if nobody has. "later": another instance is busy with it, or it failed; look again."""
        for attempt in range(1, ATTEMPTS + 1):
            run_id = attempt_id(day, attempt)
            status = await self.store.run_status(run_id, stale_before=self.clock() - STALE)
            if status in ("succeeded", "partial"):
                return "done"
            if status == "running":
                return "later"
            if status in ("failed", "stale"):
                continue
            if not await self.store.claim_run(run_id, self.owner, self.clock()):
                return "later"
            log.info("summary job: run %s for %s starts (attempt %d of %d)", run_id, day, attempt, ATTEMPTS)
            status = await self.run_job(run_id, day)
            log.log(logging.INFO if status == "succeeded" else logging.ERROR, "summary job: run %s is %s", run_id, status)
            return "later" if status == "failed" else "done"
        log.error("summary job: no run of %s succeeded in %d attempts; the older cards stay. See finance_chat_summary_runs", day, ATTEMPTS)
        return "done"

    async def loop(self) -> None:
        finished: dt.date | None = None
        while True:
            now = self.clock().astimezone(self.tz)
            day = now.date()
            wait = RETRY
            if day == finished:
                wait = self._due(day + dt.timedelta(days=1)) - now
            elif now < self._due(day):
                wait = self._due(day) - now
            else:
                try:
                    if await self.run_day(day) == "done":
                        finished = day
                        continue
                except SummaryTablesMissing as exc:
                    log.error("summary job: %s", exc)
                    finished = day
                    continue
                except Exception as exc:  # noqa: BLE001 - the chat goes on without the job
                    log.error("summary job: %s: %s", type(exc).__name__, str(exc)[:300])
            await self.sleep(max(1.0, min(wait, LONGEST_SLEEP).total_seconds()))

    def _due(self, day: dt.date) -> dt.datetime:
        # in UTC, so that a difference is real time also on the day the clocks change
        return dt.datetime.combine(day, self.at, tzinfo=self.tz).astimezone(dt.timezone.utc)

    def start(self) -> None:
        log.info("summary job: every day at %s (%s)", self.at.strftime("%H:%M"), self.tz.key)
        self._task = asyncio.create_task(self.loop(), name="summary-schedule")

    async def stop(self) -> None:
        """A run in progress is marked as failed, so the next start of the app can try again."""
        if self._task is not None:
            self._task.cancel()
            await asyncio.wait({self._task}, timeout=STOP_SECONDS)


def build_schedule(service: Any) -> SummarySchedule | None:
    """The schedule of a chat service, or None when it is off or there is nowhere to store cards."""
    s = service.orchestrator.settings
    if not s.summary_schedule_enabled:
        return None
    if service.store is None:
        log.error("SUMMARY_SCHEDULE_ENABLED is on, but app storage is not configured: the summary job will not run")
        return None
    store = SummaryStore.from_store(service.store)

    async def job(run_id: str, day: dt.date) -> str:
        from .run import run_job

        result = await run_job(s, deps=service.orchestrator.deps, store=store, trigger="schedule", run_id=run_id, today=day)
        for error in result.errors:
            log.error("summary job: %s", error)
        return result.status

    return SummarySchedule(store, job, at=dt.time.fromisoformat(s.summary_schedule_time), tz=ZoneInfo(s.summary_schedule_timezone))
