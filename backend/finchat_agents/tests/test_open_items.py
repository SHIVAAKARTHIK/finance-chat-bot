"""Counts of personal-data columns, the clear-context error reply, the daily question limit, and retries in the
Anthropic SDK engine (fakes only)."""
from __future__ import annotations

import logging

import httpx
import pytest

from finchat_agents.access import Role, UserAccess
from finchat_agents.api.daily_limit import WINDOW_S, DailyLimit
from finchat_agents.api.service import ChatService, Identity
from finchat_engine_anthropic.loop import run_loop_sdk
from finchat_agents.storage.aiops import AiopsStore
from finchat_agents.storage.writer import BackgroundWriter
from finchat_agents.tools.sql_guard import GuardError, guard_sql

from .conftest import add_tool
from .test_agents import kb, make_orch  # noqa: F401 - kb is a fixture
from finchat_engine_anthropic.tests.test_sdk_engine import _msg, _text, _use, make_llm
from finchat_engine_anthropic.tests.test_sdk_engine import httpx as sdk_httpx
from .test_storage_api import ACCESS, FakeExecutor, app_for, fast_script

FACTS = "lakehouse_mvpai.silver.adra_account_facts"
NO_PII = UserAccess(user_id="u", role=Role(name="finance_all", domains=["*"]))


# ---------------------------------------------------------------- counts of personal-data columns

@pytest.mark.parametrize("sql", [
    f"SELECT COUNT(PREPARER_NAME) AS n FROM {FACTS}",
    f"SELECT COUNT(DISTINCT f.PREPARER_NAME) AS n, ACCOUNT_STATUS FROM {FACTS} f GROUP BY ACCOUNT_STATUS ORDER BY n DESC",
    f"SELECT approx_count_distinct(PREPARER_NAME) AS n FROM {FACTS}",
    f"SELECT COUNT(DISTINCT PREPARER_NAME, APPROVER_NAME) AS n FROM {FACTS}",
    f"WITH c AS (SELECT ACCOUNT_STATUS, COUNT(PREPARER_NAME) AS n FROM {FACTS} GROUP BY ACCOUNT_STATUS) "
    "SELECT SUM(n) AS total FROM c",
    f"SELECT ACCOUNT_STATUS FROM {FACTS} GROUP BY ACCOUNT_STATUS HAVING COUNT(DISTINCT PREPARER_NAME) > 1",
])
def test_a_plain_count_of_people_is_shown(kb, sql):
    assert guard_sql(sql, kb, NO_PII, 100).masked_columns == set()


@pytest.mark.parametrize("select, masked", [
    ("COUNT(CASE WHEN PREPARER_NAME = 'x' THEN 1 END) AS n", {"n"}),
    ("COUNT(NULLIF(PREPARER_NAME, 'x')) AS n", {"n"}),
    ("COUNT_IF(PREPARER_NAME = 'x') AS n", {"n"}),
    ("COUNT(PREPARER_NAME) AS n, MAX(PREPARER_NAME) AS who", {"who"}),
    ("CONCAT_WS(PREPARER_NAME, COUNT(PREPARER_NAME)) AS c", {"c"}),
    ("COLLECT_SET(PREPARER_NAME) AS names", {"names"}),
])
def test_anything_that_could_tell_about_a_person_stays_masked(kb, select, masked):
    assert guard_sql(f"SELECT {select} FROM {FACTS}", kb, NO_PII, 100).masked_columns == masked


def test_a_count_over_a_value_built_from_personal_data_stays_masked(kb):
    sql = f"SELECT COUNT(x) AS n FROM (SELECT CASE WHEN PREPARER_NAME = 'x' THEN 1 END AS x FROM {FACTS}) s"
    assert guard_sql(sql, kb, NO_PII, 100).masked_columns == {"n"}


@pytest.mark.parametrize("sql", [
    f"SELECT COUNT(*) FILTER (WHERE PREPARER_NAME = 'x') AS n FROM {FACTS}",
    f"SELECT COUNT(DISTINCT PREPARER_NAME) AS n FROM {FACTS} WHERE PREPARER_NAME = 'x'",
    f"SELECT COUNT(PREPARER_NAME) AS n FROM {FACTS} GROUP BY PREPARER_NAME",
])
def test_filtering_or_grouping_by_a_person_is_still_refused(kb, sql):
    with pytest.raises(GuardError, match="personal data"):
        guard_sql(sql, kb, NO_PII, 100)


# ---------------------------------------------------------------- clear context

async def test_clear_context_error_shows_no_internal_text(kb, caplog):
    class Broken(FakeExecutor):
        async def query(self, sql, params):
            raise RuntimeError("[UNRESOLVED_COLUMN] context_start_turn in secret_table")

    orch, *_ = make_orch(kb, [], [], allow_request_identity=True)
    service = ChatService(orch, ACCESS, store=AiopsStore(Broken()), writer=BackgroundWriter())
    transport = httpx.ASGITransport(app=app_for(service))
    with caplog.at_level(logging.ERROR):
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
            r = await client.post("/v3/conversations/c1/clear-context", params={"user_id": "obj-cfo"})
    assert r.status_code == 503 and r.json() == {"detail": "The context could not be cleared right now."}
    assert "UNRESOLVED_COLUMN" in caplog.text  # the reason is in the application log


# ---------------------------------------------------------------- daily limit

class History(FakeExecutor):
    def __init__(self, ids=(), fail_history=False):
        super().__init__()
        self.ids, self.fail_history = list(ids), fail_history

    async def query(self, sql, params):
        if "INTERVAL 24 HOURS" in sql:
            self.queries.append((sql, params))
            if self.fail_history:
                raise RuntimeError("warehouse unavailable")
            return [{"message_id": i} for i in self.ids]
        return await super().query(sql, params)


async def test_limit_counts_stored_and_new_questions_once_each():
    history = History(["a"])
    limit = DailyLimit(3, AiopsStore(history))
    assert await limit.accept("u", "b")
    history.ids = ["a", "b"]  # the row of an accepted question appears later: it is not counted twice
    assert await limit.accept("u", "c")
    assert not await limit.accept("u", "d")
    sql, params = history.queries[0]
    assert "user_id = :uid" in sql and "LIMIT 3" in sql and params == {"uid": "u"}
    assert sql.lstrip().startswith("SELECT")


async def test_limit_forgets_after_24_hours_and_is_per_user():
    now = {"t": 1000.0}
    limit = DailyLimit(1, None, clock=lambda: now["t"])
    assert await limit.accept("u", "1") and not await limit.accept("u", "2") and await limit.accept("v", "3")
    now["t"] += WINDOW_S + 1
    assert await limit.accept("u", "4")


async def test_limit_still_works_when_the_history_cannot_be_read():
    limit = DailyLimit(1, AiopsStore(History(fail_history=True)))
    assert await limit.accept("u", "1") and not await limit.accept("u", "2")


async def test_no_limit_by_default(kb):
    history = History()
    orch, *_ = make_orch(kb, *fast_script())
    service = ChatService(orch, ACCESS, store=AiopsStore(history), writer=BackgroundWriter())
    env = await service.chat("How many account reconciliations are there?", Identity(user_id="obj-cfo"))
    assert env.status == "answered" and not any("INTERVAL 24 HOURS" in q for q, _ in history.queries)


async def test_a_question_over_the_limit_is_refused_without_models_or_storage(kb, caplog):
    history = History(["a", "b"])
    orch, sql_p, resp_p, server, sink = make_orch(kb, [], [], daily_question_limit=2)
    service = ChatService(orch, ACCESS, store=AiopsStore(history), writer=BackgroundWriter())
    with caplog.at_level(logging.INFO, logger="finchat_agents.audit"):
        env = await service.chat("How many account reconciliations are there?", Identity(user_id="obj-cfo"),
                                 conversation_id="c1")
    await service.writer.flush()
    assert env.status == "declined" and "limit of 2 questions" in env.answer and env.conversation_id == "c1"
    assert sql_p.calls == [] and resp_p.calls == [] and server.queries == [] and history.statements == []
    assert "decision=block check=daily_limit" in caplog.text


# ---------------------------------------------------------------- retries in the SDK engine

def _failing_llm(failures: list, responses: list, bodies: list):
    """The real SDK client over a fake network: each entry of `failures` (None = succeed) is used for one request."""
    llm = make_llm(responses, bodies)
    inner = llm.provider.sdk_client()._client._transport.handler

    def handler(request):
        failure = failures.pop(0) if failures else None
        if failure == "timeout":
            bodies.append("timeout")
            raise sdk_httpx.ReadTimeout("slow", request=request)
        if failure:
            bodies.append(failure)
            return sdk_httpx.Response(failure, json={"type": "error", "error": {"type": "x", "message": "busy"}})
        return inner(request)

    llm.provider.sdk_client()._client._transport.handler = handler
    return llm


async def _sdk(llm, ctx):
    from finchat_agents.llm.types import Message

    return await run_loop_sdk(llm=llm, system="sys", messages=[Message.user("q")], tools=[add_tool], ctx=ctx,
                              agent="test", max_steps=15, retry_base_delay=0.001)


async def test_sdk_engine_tries_a_timed_out_request_only_twice(make_ctx):
    bodies: list = []
    r = await _sdk(_failing_llm(["timeout"] * 5, [_msg([_text("never")], "end_turn")], bodies), make_ctx())
    assert (r.status, r.stop_reason) == ("partial", "model_error") and bodies == ["timeout", "timeout"]


async def test_sdk_engine_retries_a_busy_model_four_times(make_ctx):
    bodies: list = []
    r = await _sdk(_failing_llm([429] * 9, [_msg([_text("never")], "end_turn")], bodies), make_ctx())
    assert r.stop_reason == "model_error" and bodies == [429] * 4


async def test_sdk_engine_continues_after_a_retry_without_running_a_tool_twice(make_ctx):
    bodies: list = []
    llm = _failing_llm([None, 503, None], [_msg([_use("add", {"a": 2, "b": 2})]), _msg([_text("4")], "end_turn")], bodies)
    r = await _sdk(llm, make_ctx())
    assert (r.status, r.text, r.steps, r.llm_calls) == ("final", "4", 2, 2)
    assert [t.name for t in r.tool_calls] == ["add"]
    assert bodies[1] == 503 and bodies[2]["messages"][-1]["content"][0]["tool_use_id"] == "tu_1"
