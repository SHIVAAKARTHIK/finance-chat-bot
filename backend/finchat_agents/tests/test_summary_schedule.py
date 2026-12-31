"""The daily start of the summary job: due time, one run per day over several instances, retries, and stopping the app."""
from __future__ import annotations

import asyncio
import datetime as dt
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

import finchat_agents.summary.run as run_module
from finchat_agents.config import Settings
from finchat_agents.storage.aiops import AiopsStore
from finchat_agents.storage.summary_store import SummaryStore, SummaryTablesMissing, build_claim
from finchat_agents.summary.schedule import SummarySchedule, attempt_id, build_schedule

IST = ZoneInfo("Asia/Kolkata")
DAY = dt.date(2026, 12, 24)
RUNS = "finance_chat_summary_runs"


def ist(hour: int, minute: int = 0, day: dt.date = DAY) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(hour, minute), tzinfo=IST)


class RunsTable:
    """The run table as Databricks would keep it, shared by the instances of a test."""

    def __init__(self):
        self.rows: dict[str, dict] = {}
        self.error: Exception | None = None

    async def execute(self, statements):
        await asyncio.sleep(0)
        for sql, p in statements:
            if self.error:
                raise self.error
            if "WHEN NOT MATCHED THEN INSERT (run_id" in sql:
                self.rows.setdefault(p["run_id"], {"status": "running", "error_message": p["owner"], "started_at": p["now"]})

    async def query(self, sql, params):
        await asyncio.sleep(0)
        if self.error:
            raise self.error
        row = self.rows.get(params.get("run_id"))
        return [{**row, "is_old": "before" in params and row["started_at"] < params["before"]}] if row else []


class Instance:
    """One instance of the app with a clock that moves only when the schedule sleeps."""

    def __init__(self, table: RunsTable, now: dt.datetime, statuses=("succeeded",), at=dt.time(7, 0), stop_after: int = 1):
        self.table, self.now, self.statuses, self.left = table, now, list(statuses), stop_after
        self.runs: list[tuple[dt.date, dt.datetime]] = []
        self.slept: list[float] = []
        self.schedule = SummarySchedule(SummaryStore(table), self.job, at=at, tz=IST, clock=lambda: self.now, sleep=self.sleep)

    async def job(self, run_id, day):
        assert self.table.rows[run_id]["status"] == "running"  # claimed before the work starts
        self.runs.append((day, self.now))
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        self.table.rows[run_id]["status"] = status
        return status

    async def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += dt.timedelta(seconds=seconds)
        if len(self.slept) >= self.left:
            raise asyncio.CancelledError

    async def go(self):
        with pytest.raises(asyncio.CancelledError):
            await self.schedule.loop()


async def test_it_runs_once_a_day_at_the_set_time():
    app = Instance(RunsTable(), ist(5, 30), stop_after=60)
    await app.go()
    assert [(d, t.astimezone(IST).strftime("%H:%M")) for d, t in app.runs[:2]] == [(DAY, "07:00"), (DAY + dt.timedelta(days=1), "07:00")]
    assert len(app.runs) == len({d for d, _ in app.runs}) and max(app.slept) <= 3600


async def test_an_app_that_was_down_at_the_set_time_catches_up_and_a_restart_does_not_repeat_it():
    table = RunsTable()
    late = Instance(table, ist(11))
    await late.go()
    restarted = Instance(table, ist(13))
    await restarted.go()
    assert [d for d, _ in late.runs] == [DAY] and restarted.runs == []


async def test_the_day_is_the_day_of_the_time_zone_not_of_utc():
    app = Instance(RunsTable(), ist(1), at=dt.time(0, 30))  # still the day before in UTC
    await app.go()
    assert app.runs[0][0] == DAY


async def test_of_several_instances_one_does_the_run():
    table = RunsTable()
    apps = [Instance(table, ist(7)) for _ in range(4)]
    await asyncio.gather(*(a.go() for a in apps))
    assert sum(len(a.runs) for a in apps) == 1 and len(table.rows) == 1


async def test_a_refused_write_means_the_other_instance_has_the_run():
    class Refusing(RunsTable):
        async def execute(self, statements):
            self.rows[attempt_id(DAY, 1)] = {"status": "running", "error_message": "claimed by another", "started_at": ist(7)}
            raise RuntimeError("[DELTA_CONCURRENT_APPEND] try again")

    app = Instance(Refusing(), ist(7))
    assert await app.schedule.run_day(DAY) == "later" and app.runs == []


async def test_a_failed_run_is_tried_three_times_and_a_partial_one_is_not():
    failing = Instance(RunsTable(), ist(7), statuses=["failed"], stop_after=8)
    await failing.go()
    assert [t.astimezone(IST).strftime("%H:%M") for _, t in failing.runs] == ["07:00", "07:30", "08:00"]
    partial = Instance(RunsTable(), ist(7), statuses=["partial"], stop_after=5)
    await partial.go()
    assert len(partial.runs) == 1


async def test_a_run_that_was_cut_off_is_repeated_after_two_hours():
    table = RunsTable()
    table.rows[attempt_id(DAY, 1)] = {"status": "running", "error_message": None, "started_at": ist(7)}
    app = Instance(table, ist(7, 10), stop_after=8)
    await app.go()
    assert [t.astimezone(IST).strftime("%H:%M") for _, t in app.runs] == ["09:10"]


async def test_databricks_being_down_does_not_end_the_schedule():
    table = RunsTable()
    table.error = RuntimeError("warehouse unavailable")
    app = Instance(table, ist(7), stop_after=2)
    await app.go()
    assert app.runs == [] and app.slept == [1800, 1800]


async def test_missing_tables_are_reported_once_a_day(caplog):
    table = RunsTable()
    table.error = RuntimeError("[TABLE_OR_VIEW_NOT_FOUND]")
    with pytest.raises(SummaryTablesMissing):
        await SummaryStore(table).run_status("x", ist(7))
    app = Instance(table, ist(7), stop_after=5)
    await app.go()
    assert caplog.text.count("Summary tables not found") == 1


def test_the_claim_only_adds_a_row():
    sql, params = build_claim("lakehouse_mvpai", "aiops", "r1", "me", ist(7))
    assert sql.startswith(f"MERGE INTO lakehouse_mvpai.aiops.{RUNS} ") and "WHEN MATCHED" not in sql and params["owner"] == "claimed by me"
    with pytest.raises(Exception):
        build_claim("lakehouse_mvpai", "silver", "r1", "me", ist(7))


# ---------------------------------------------------------------- settings and the app
def service(store, **settings):
    s = Settings(_env_file=None, **settings)
    return SimpleNamespace(orchestrator=SimpleNamespace(settings=s, deps="deps of the app"), store=store)


async def test_it_is_off_by_default_and_needs_storage(caplog, monkeypatch):
    store = AiopsStore(RunsTable())
    assert build_schedule(service(store)) is None
    assert build_schedule(service(None, summary_schedule_enabled=True)) is None and "storage is not configured" in caplog.text
    seen = {}

    async def run_job(s, **kw):
        seen.update(kw)
        return SimpleNamespace(status="succeeded", errors=[])

    monkeypatch.setattr(run_module, "run_job", run_job)
    schedule = build_schedule(service(store, summary_schedule_enabled=True, summary_schedule_time="06:15", summary_schedule_timezone="UTC"))
    assert (schedule.at, schedule.tz.key) == (dt.time(6, 15), "UTC")
    assert await schedule.run_day(DAY) == "done"
    assert (seen["trigger"], seen["today"], seen["run_id"], seen["deps"]) == ("schedule", DAY, attempt_id(DAY, 1), "deps of the app")


def test_time_and_time_zone_are_checked_at_the_start():
    assert Settings(_env_file=None, summary_schedule_time=1050).summary_schedule_time == "17:30"  # unquoted 17:30 in YAML
    for wrong in ({"summary_schedule_time": "7am"}, {"summary_schedule_time": "24:00"}, {"summary_schedule_timezone": "India"}):
        with pytest.raises(ValidationError, match="SUMMARY_SCHEDULE"):
            Settings(_env_file=None, **wrong)


async def test_stopping_the_app_ends_the_schedule_in_the_middle_of_a_run():
    started, ended = asyncio.Event(), []

    async def job(run_id, day):
        started.set()
        try:
            await asyncio.sleep(3600)
        finally:
            ended.append(run_id)

    schedule = SummarySchedule(SummaryStore(RunsTable()), job, at=dt.time(7), tz=IST, clock=lambda: ist(7))
    schedule.start()
    await asyncio.wait_for(started.wait(), 5)
    await schedule.stop()
    assert ended == [attempt_id(DAY, 1)] and schedule._task.cancelled()


async def test_the_app_starts_and_stops_it(monkeypatch):
    import finchat_agents.api.app as app_module
    from fastapi import FastAPI

    order = []

    class Fake:
        def start(self):
            order.append("start")

        async def stop(self):
            order.append("stop")

    async def close():
        order.append("close")

    monkeypatch.setattr(app_module, "build_schedule", lambda svc: Fake())
    monkeypatch.setattr(app_module, "create_router", lambda svc, identity: __import__("fastapi").APIRouter())
    svc = SimpleNamespace(orchestrator=SimpleNamespace(settings=Settings(_env_file=None)), close=close)
    app = FastAPI()
    app_module.mount_v3(app, svc, warm=False)
    async with app.router.lifespan_context(app):
        order.append("serving")
    assert order == ["start", "serving", "stop", "close"]
