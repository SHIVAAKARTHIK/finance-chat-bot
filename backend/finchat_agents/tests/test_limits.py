"""The switches for speed, size and cost: each one off (nothing changes) and on. Fake models and data only."""
from __future__ import annotations

import json

import pytest
import yaml
from pydantic import ValidationError

from finchat_agents.agents.answer_cache import AnswerCache
from finchat_agents.agents.policy import policy_text
from finchat_agents.agents.specialists import limited_tasks
from finchat_agents.config import Settings
from finchat_agents.eval.promote import feedback_query, promote, to_case
from finchat_agents.eval.run import pack_cases
from finchat_agents.versions import fingerprint, versions
from text2sql_kit.engines.python_loop import run_loop
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake
from text2sql_kit.llm.fake import FakeProvider
from text2sql_kit.llm.types import Message, ModelHandle, TextBlock, ToolResultBlock, ToolUseBlock
from text2sql_kit.runtime.engine import execute_tool
from text2sql_kit.runtime.llm_call import traced_complete
from text2sql_kit.runtime.size_guard import RequestTooLarge, limits_for, query_signature, trim_messages
from text2sql_kit.runtime.tools import Budget, ToolContext, ToolError, tool
from text2sql_kit.llm.types import ToolCall
from text2sql_kit.testing import make_ctx, sink  # noqa: F401
from text2sql_kit.testing_anthropic import make_llm

from .test_agents import ALL, COUNT_SQL, make_orch, route, writer

Q = "How many account reconciliations are there?"
SUBMIT_SQL = {"sql": COUNT_SQL, "explanation": "Counted."}


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def test_defaults_change_nothing():
    s = Settings(_env_file=None)
    assert not any((s.agent_max_llm_calls, s.model_context_limit, s.model_context_limits, s.agent_input_budgets, s.analyst_max_sql_tasks,
                    s.supersede_by_signature_enabled, s.answer_cache_reask_minutes, s.record_versions_enabled))
    assert s.data_result_chars == 20_000 and s.analyst_parallel_tasks_enabled
    limits = limits_for(Budget.from_settings(s), "any-model", "sql_agent", 4096)
    assert (limits.trim, limits.hard, limits.room) == (s.request_trim_tokens, s.request_max_tokens, 0)


# ---------------------------------------------------------------- model calls

@tool("look", "Look.", {"type": "object", "properties": {}})
async def _look(args, ctx):
    return "seen"


async def test_the_loop_stops_at_the_call_limit_and_writes_down_what_it_has(make_ctx):  # noqa: F811
    p = FakeProvider([fake.tool_call("look"), fake.tool_call("look"), fake.text("Found two things; the third is missing.")])
    ctx = make_ctx(max_llm_calls=2)
    r = await run_loop(llm=ModelHandle(p, "m"), system="s", messages=[Message.user("q")], tools=[_look], ctx=ctx, agent="a", max_steps=9)
    assert (r.status, r.stop_reason, r.fallback) == ("partial", "max_llm_calls", False) and r.text.startswith("Found two")
    assert len(p.calls) == 3  # the limit, and one call to close


async def test_the_sdk_engine_stops_at_the_call_limit(make_ctx):  # noqa: F811
    from .test_slow_answers import _msg, _run, _use

    bodies: list = []
    llm = make_llm([_msg([_use("look", {}, "1")]), _msg([_use("look", {}, "2")])], bodies)
    r = await _run(llm, make_ctx(max_llm_calls=2), [_look])
    assert (r.status, r.stop_reason) == ("partial", "max_llm_calls") and len(bodies) == 2 and "limit of model calls" in r.text


async def test_the_answer_is_still_written_after_the_limit(kb):
    script = [fake.tool_calls([route("complex", Q)]), fake.tool_call("run_sql", {"sql": COUNT_SQL}), fake.text("97 found, more is missing.")]
    orch, sql_p, resp_p, *_ = make_orch(kb, script, [writer("There are 97 so far.")], deep_analysis=True, agent_max_llm_calls=2)
    env = await orch.answer(Q, ALL)
    assert env.status == "partial" and "97" in env.answer and env.debug.stop_reason == "max_llm_calls"
    assert len(sql_p.calls) == 3


# ---------------------------------------------------------------- size of one result

@pytest.mark.parametrize("name,limit,cut", [("run_sql", 20_000, False), ("run_sql", 2000, True), ("describe_table", 2000, False)])
async def test_only_data_results_get_the_smaller_limit(make_ctx, name, limit, cut):  # noqa: F811
    @tool(name, "x", {"type": "object", "properties": {}})
    async def big(args, ctx):
        return {"columns": ["a"], "rows": [["x" * 40] for _ in range(100)], "row_count": 100}

    rec = await execute_tool(ToolCall(id="1", name=name, input={}), 1, tool_map={name: big}, ctx=make_ctx(max_data_chars=limit), agent="a")
    out = json.loads(rec.output)  # whole rows, still valid
    assert (len(rec.output) <= 2000) is cut and ("cut" in out) is cut and len(rec.raw["rows"]) == 100


@pytest.mark.parametrize("value", [999, 20_001])
def test_result_size_has_bounds(value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_result_chars=value)


# ---------------------------------------------------------------- what the model can take

def test_limits_from_the_model_and_the_agent():
    b = Budget(model_context_limit=200_000, model_context_limits={"gpt-oss": 50_000, "gpt-oss-20b": 30_000}, agent_input_budgets={"sql_agent": 20_000})
    assert limits_for(b, "openai.GPT-OSS-120b", "x", 10_000).room == 40_000
    assert limits_for(b, "openai.gpt-oss-20b", "x", 10_000).room == 20_000  # the most exact name wins
    x = limits_for(b, "openai.gpt-oss-120b", "x", 10_000)
    assert (x.trim, x.hard) == (32_000, 38_000)
    assert limits_for(b, "openai.gpt-oss-120b", "sql_agent", 10_000).trim == 20_000
    big = limits_for(b, "claude", "x", 4096)
    assert (big.trim, big.hard) == (70_000, 120_000)  # the fixed limits are lower
    assert limits_for(b.model_copy(update={"response_token_reserve": 30_000}), "gpt-oss-120b", "x", 10_000).room == 20_000
    assert limits_for(Budget(model_context_limit=100), "m", "x", 4096).hard == 1  # no room at all is not "no limit"


async def test_a_nearly_full_model_is_logged_and_a_full_one_is_not_called(make_ctx, sink):  # noqa: F811
    p = FakeProvider([fake.text("ok"), fake.text("ok")])

    async def ask(chars):
        return await traced_complete(ModelHandle(p, "m"), make_ctx(model_context_limit=1100), agent="a", step=1, system="",
                                     messages=[Message.user("x" * chars)], tools=[], max_tokens=100)

    await ask(300)
    assert not [e for e in sink.events if e.name == "context_warning"]
    await ask(2600)  # about 867 of 1000 tokens
    warned = [e for e in sink.events if e.name == "context_warning"]
    assert len(warned) == 1 and "87%" in warned[0].payload["output"]
    with pytest.raises(RequestTooLarge):
        await ask(2900)
    assert len(p.calls) == 2


def test_wrong_size_settings_stop_the_start(kb):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, context_warning_threshold=0.9, context_critical_threshold=0.8)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, agent_input_budgets={"sql_agent": 0})
    with pytest.raises(ValueError, match="sql_agnet.*sql_agent"):
        make_orch(kb, [], [], agent_input_budgets={"sql_agnet": 1000})


# ---------------------------------------------------------------- the same query again

def _talk(*queries):
    out = [Message.user("q")]
    for i, (sql, result, error) in enumerate(queries, 1):
        out.append(Message(role="assistant", content=[ToolUseBlock(id=str(i), name="run_sql", input={"sql": sql})]))
        out.append(Message(role="user", content=[ToolResultBlock(tool_use_id=str(i), content=result, is_error=error)]))
    return [*out, Message(role="user", content=[TextBlock(text="go on")])]


def _shown(messages):
    return [b.content for m in messages for b in m.content if isinstance(b, ToolResultBlock)]


@pytest.mark.parametrize("on", [False, True])
def test_only_a_repeated_query_replaces_an_old_result(on):
    old, other, new = "old " * 500, "other " * 500, "new " * 500
    m = _talk(("SELECT 1  FROM t;", old, False), ("SELECT 2 FROM t", other, False), ("SELECT 1 FROM t", new, False))
    done = trim_messages("", m, [], 100, supersede=on)
    assert _shown(m)[1:] == [other, new] and (_shown(m)[0] != old) is on and bool(done) is on
    m = _talk(("SELECT 1", old, False), ("SELECT 1", "failed", True))  # a failed repeat replaces nothing
    trim_messages("", m, [], 100, supersede=True)
    assert _shown(m)[0] == old


def test_query_signature_keeps_values_apart():
    assert query_signature("SELECT a\n  FROM t ;") == query_signature("SELECT a FROM t")
    assert query_signature("... WHERE x = 'UK'") != query_signature("... WHERE x = 'uk'")


# ---------------------------------------------------------------- the analyst

async def test_the_analyst_has_a_task_limit_per_analysis(make_ctx):  # noqa: F811
    capped = limited_tasks(_look, 2, True)
    ctx = make_ctx()

    def call(run):
        return capped.handler({}, ToolContext(run=run, agent="analyst_agent", step=1, call_id="1"))

    first, second = ctx.child(), ctx.child()
    assert [await call(first), await call(first)] == ["seen", "seen"]
    with pytest.raises(ToolError, match="at most 2"):
        await call(first)
    assert await call(second) == "seen"  # another analysis has its own
    assert limited_tasks(_look, 0, False).handler is _look.handler and not limited_tasks(_look, 0, False).parallel_safe


def test_the_analyst_settings_reach_the_agent(kb):
    on, *_ = make_orch(kb, [], [], analyst_max_sql_tasks=3, analyst_parallel_tasks_enabled=False)
    off, *_ = make_orch(kb, [], [])
    assert not on.analyst_agent.tools[0].parallel_safe and off.analyst_agent.tools[0].parallel_safe
    text = policy_text(Settings(_env_file=None, analyst_max_sql_tasks=3, agent_max_llm_calls=40))
    assert "at most 3 tasks" in text and "At most 40 model calls" in text


# ---------------------------------------------------------------- asked again a moment later

@pytest.mark.parametrize("minutes,conversation,again", [(0, "c1", False), (10, "c1", True), (10, "c2", False)])
async def test_asked_again_in_the_same_chat_is_worked_out_again(kb, minutes, conversation, again):
    script = [fake.tool_calls([route("simple_data", Q)]), fake.tool_call("submit_sql", SUBMIT_SQL)] * 2
    orch, _, _, server, _ = make_orch(kb, script, [writer("There are 97.")] * 2, answer_cache_reask_minutes=minutes)
    await orch.answer(Q, ALL, conversation_id="c1")
    before = len(server.queries)
    env = await orch.answer(Q, ALL, conversation_id=conversation)
    assert env.debug.cache_hit is not again and (len(server.queries) > before) is again


def test_asked_again_ends_after_the_time():
    now = [0.0]
    c = AnswerCache(3600, clock=lambda: now[0], reask_s=600)
    c.given(("k",), "c1")
    now[0] = 599
    assert c.asked_again(("k",), "c1") and not c.asked_again(("k",), "c2")
    now[0] = 600
    assert not c.asked_again(("k",), "c1")


# ---------------------------------------------------------------- versions

@pytest.mark.parametrize("on", [False, True])
async def test_versions_are_stored_with_the_question(kb, on):
    orch, *_, sink_ = make_orch(kb, [fake.tool_calls([route("simple_data", Q)]), fake.tool_call("submit_sql", SUBMIT_SQL)],
                                [writer("There are 97.")], record_versions_enabled=on)
    await orch.answer(Q, ALL)
    found = [e.payload["output"] for e in sink_.events if e.name == "versions"]
    assert bool(found) is on
    if on:
        assert {"prompts", "knowledge", "pack", "kit"} <= set(found[0])


def test_a_fingerprint_follows_the_text(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d, end in ((a, b"\n"), (b, b"\r\n")):
        d.mkdir()
        (d / "x.md").write_bytes(b"one" + end)
    assert fingerprint([a]) == fingerprint([b])
    (b / "x.md").write_bytes(b"two\n")
    assert fingerprint([a]) != fingerprint([b])
    assert versions(Settings(_env_file=None, guardrails_enabled=False)).get("guardrails") is None


# ---------------------------------------------------------------- cases from feedback

def row(**kw):
    return {"feedback_id": "abcdef1234", "rating": -1, "question_text": "q", "standalone_question": "Total for 2025?", "sql_text": "", "expected_answer": "", **kw}


def test_feedback_becomes_a_case():
    case, _ = to_case(row(rating=1, sql_text="SELECT 1"))
    assert case.reference_sql == "SELECT 1" and case.question == "Total for 2025?" and case.id == "fb-abcdef12"
    case, _ = to_case(row(expected_answer="It is 1,250.50 for 2025"))
    assert case.expect == {"kind": "answer", "numbers": ["1250.50"]}
    for bad in (row(expected_answer="wrong company"), row(rating=1, sql_text="SELECT 1;\nSELECT 2"), row(rating=1, sql_text="-- NOT RUN: x\nSELECT 1"),
                row(question_text="", standalone_question=None)):
        assert to_case(bad)[0] is None and to_case(bad)[1]


def test_promote_adds_new_cases_and_keeps_edited_ones(tmp_path):
    out = tmp_path / "r" / "cases.yaml"
    rows = [row(rating=1, sql_text="SELECT 1"), row(feedback_id="zzzzzzzz99")]
    added, left = promote(rows, out)
    assert added == 1 and len(left) == 1 and left[0].startswith("zzzzzzzz")
    data = yaml.safe_load(out.read_text(encoding="utf-8"))
    data["cases"][0]["question"] = "edited"
    out.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert promote([*rows, row(feedback_id="11111111", expected_answer="5")], out)[0] == 1
    assert [c.question for c in pack_cases(out)] == ["edited", "Total for 2025?"]  # the evaluation reads the file


def test_the_feedback_query_only_reads():
    sql = feedback_query("cat", "aiops")
    assert sql.startswith("SELECT") and "review_status = 'accepted'" in sql and "user_id" not in sql
