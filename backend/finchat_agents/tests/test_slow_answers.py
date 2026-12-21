"""Hard questions: request size limits, retries of timed-out calls, whole-row cuts, and what the user is told when a
question cannot be finished (fake providers and fake data service, both ReAct engines)."""
from __future__ import annotations

import asyncio
import json

import pytest

from finchat_agents.llm import fake
from finchat_agents.llm.fake import FakeProvider
from finchat_agents.llm.types import (LLMError, Message, TextBlock, ToolResultBlock, ToolSpec, ToolUseBlock)
from finchat_agents.runtime.llm_call import traced_complete
from finchat_agents.runtime.engine import serialize_output
from finchat_engine_python.loop import run_loop
from finchat_agents.runtime.retry import call_with_retry
from finchat_agents.runtime.size_guard import (KEEP_ERROR_CHARS, RequestTooLarge, estimate_tokens, trim_messages)
from finchat_agents.runtime.tools import ToolError, tool
from finchat_agents.tools.run_sql import RESULTS_KEY, SqlResult

from .conftest import handle
from .test_agents import ALL, COUNT_SQL, make_orch, route, writer, kb  # noqa: F401 - kb is a fixture
from finchat_engine_anthropic.tests.test_sdk_engine import _msg, _run, _text, _use, make_llm

BIG = "x" * 3000  # about 1000 estimated tokens


def _step(call_id: str, name: str, output: str, error: bool = False) -> list[Message]:
    return [Message(role="assistant", content=[ToolUseBlock(id=call_id, name=name, input={"sql": "SELECT 1"})]),
            Message(role="user", content=[ToolResultBlock(tool_use_id=call_id, content=output, is_error=error)])]


def _history() -> list[Message]:
    return [Message.user("the question " + BIG),
            *_step("a", "describe_table", "page " + BIG),
            *_step("b", "run_sql", "failure " + BIG, error=True),
            *_step("c", "run_sql", "rows " + BIG),
            *_step("d", "ask_sql_agent", "finding " + BIG),
            *_step("e", "get_column_values", "newest " + BIG)]


def _results(messages: list[Message]) -> dict[str, str]:
    return {b.tool_use_id: b.content for m in messages for b in m.content if isinstance(b, ToolResultBlock)}


# ---------------------------------------------------------------- what may be trimmed

def test_only_repeatable_lookups_and_old_errors_are_trimmed():
    messages = _history()
    before = _results(messages)
    trimmed = trim_messages("system", messages, [], limit=100)
    after = _results(messages)
    assert (trimmed.lookups, trimmed.errors) == (1, 1) and trimmed.tokens_after < trimmed.tokens_before
    assert "Call describe_table again" in after["a"]
    assert after["b"].startswith(before["b"][:KEEP_ERROR_CHARS]) and len(after["b"]) < 450
    # query results, agent answers and what the model has not seen yet stay exactly as they were
    assert [after[k] for k in "cde"] == [before[k] for k in "cde"]
    assert messages[0].text == "the question " + BIG
    assert [b.input for m in messages for b in m.content if isinstance(b, ToolUseBlock)] == [{"sql": "SELECT 1"}] * 5
    assert len(messages) == 11  # nothing is dropped, so every call still has its result


def test_nothing_changes_under_the_limit_or_without_one():
    for limit in (0, 1_000_000):
        messages = _history()
        assert not trim_messages("system", messages, [], limit)
        assert messages == _history()


def test_trimming_stops_once_small_enough():
    messages = [Message.user("q"), *_step("a", "describe_table", "p" * 60_000),
                *_step("b", "run_sql", "failure " + BIG, error=True), *_step("c", "run_sql", "rows")]
    trimmed = trim_messages("", messages, [], limit=estimate_tokens("", messages, []) - 10)
    assert (trimmed.lookups, trimmed.errors) == (1, 0)  # the oldest removal was enough, the rest stays
    assert _results(messages)["b"] == "failure " + BIG


def test_estimate_counts_system_tools_and_every_block():
    spec = ToolSpec(name="t", description="d" * 300)
    assert estimate_tokens("s" * 300, [Message.user("u" * 300)], [spec]) >= 300


# ---------------------------------------------------------------- the hard limit

async def test_an_oversized_request_is_not_sent(make_ctx, sink):
    provider = FakeProvider([fake.text("never")])
    ctx = make_ctx(max_request_tokens=100)
    with pytest.raises(RequestTooLarge):
        await traced_complete(handle(provider), ctx, agent="a", step=1, system="", messages=[Message.user(BIG)], tools=[])
    assert provider.calls == [] and ctx.counters.llm_calls == 0
    event = sink.events[-1]
    assert event.name == "size_guard" and event.status == "error" and "not sent" in event.payload["output"]


@tool("describe_table", "Page.", {"type": "object", "properties": {}})
async def _page(args, ctx):
    return "page " + BIG


async def test_loop_trims_before_sending_and_keeps_full_records(make_ctx, sink):
    provider = FakeProvider([fake.tool_call("describe_table", call_id="1"), fake.tool_call("describe_table", call_id="2"),
                             fake.text("done")])
    ctx = make_ctx(trim_request_tokens=1500)
    result = await run_loop(llm=handle(provider), system="s", messages=[Message.user("q")], tools=[_page], ctx=ctx,
                            agent="a", max_steps=5)
    assert result.status == "final"
    sent = _results(provider.calls[2]["messages"])
    assert "Removed to keep the request small" in sent["1"] and BIG in sent["2"]
    assert all(BIG in r.output for r in result.tool_calls)  # the records of the run are untouched
    assert any(e.name == "size_guard" and e.status == "ok" for e in sink.events)


async def test_loop_stops_with_a_partial_when_still_too_large(make_ctx):
    provider = FakeProvider([fake.tool_call("describe_table", call_id="1"), fake.text("never")])
    ctx = make_ctx(max_request_tokens=500)
    result = await run_loop(llm=handle(provider), system="s", messages=[Message.user("q")], tools=[_page], ctx=ctx,
                            agent="a", max_steps=5)
    assert (result.status, result.stop_reason, result.fallback) == ("partial", "too_large", True)
    assert len(provider.calls) == 1 and "too large" in result.text


async def test_sdk_engine_trims_the_request_the_runner_sends(make_ctx):
    bodies: list = []
    llm = make_llm([_msg([_use("describe_table", {}, "1")]), _msg([_use("describe_table", {}, "2")]),
                    _msg([_use("describe_table", {}, "3")]), _msg([_text("done")], "end_turn")], bodies)
    result = await _run(llm, make_ctx(trim_request_tokens=1500), [_page])
    assert result.status == "final" and [r.name for r in result.tool_calls] == ["describe_table"] * 3
    blocks = [b for m in bodies[-1]["messages"] for b in m["content"] if b["type"] == "tool_result"]
    assert [b["tool_use_id"] for b in blocks] == ["1", "2", "3"]
    assert "Removed to keep the request small" in json.dumps(blocks[0]) and BIG in json.dumps(blocks[-1])
    assert len(bodies) == 4 and all(BIG in r.output for r in result.tool_calls)  # each tool ran once


async def test_sdk_engine_does_not_send_an_oversized_request(make_ctx):
    bodies: list = []
    llm = make_llm([_msg([_use("describe_table", {}, "1")])], bodies)
    result = await _run(llm, make_ctx(max_request_tokens=500), [_page])
    assert (result.status, result.stop_reason, result.fallback) == ("partial", "too_large", True)
    assert len(bodies) == 1 and len(result.tool_calls) == 1


# ---------------------------------------------------------------- large tool results

def test_a_large_table_is_cut_at_whole_rows_and_keeps_its_notes():
    result = SqlResult(result_id="r1", columns=["a", "b"], rows=[[i, "v" * 100] for i in range(50)], row_count=120,
                       truncated=True, notes=["may hold duplicate loads"])
    text = serialize_output(result, limit=2000)
    out = json.loads(text)
    assert len(text) <= 2000 and out["notes"] == ["may hold duplicate loads"] and out["row_count"] == 120
    assert 0 < out["rows_shown"] == len(out["rows"]) < 50 and out["rows"][-1] == [out["rows_shown"] - 1, "v" * 100]
    assert f"first {out['rows_shown']} of 120 rows" in out["cut"]


def test_other_outputs_are_cut_as_before():
    assert serialize_output("y" * 50, limit=10).endswith("[output truncated, 40 more characters]")
    assert json.loads(serialize_output({"rows": [[1]]}, limit=100)) == {"rows": [[1]]}


# ---------------------------------------------------------------- retries

async def _attempts(error: LLMError) -> int:
    calls = 0

    async def fn():
        nonlocal calls
        calls += 1
        raise error

    async def sleep(_):
        return None

    with pytest.raises(LLMError):
        await call_with_retry(fn, attempts=4, sleep=sleep)
    return calls


async def test_a_timed_out_call_is_tried_only_twice():
    assert await _attempts(LLMError("slow", retryable=True, timed_out=True)) == 2
    assert await _attempts(LLMError("busy", retryable=True, status=429)) == 4


def test_providers_mark_timeouts():
    import anthropic
    from botocore.exceptions import ClientError, ReadTimeoutError

    from finchat_agents.llm.claude_bedrock import map_anthropic_error
    from finchat_agents.llm.gpt_oss_bedrock import map_boto_error

    assert map_anthropic_error(anthropic.APITimeoutError(request=None)).timed_out
    assert not map_anthropic_error(anthropic.APIConnectionError(request=None)).timed_out
    assert map_boto_error(ReadTimeoutError(endpoint_url="https://example.invalid")).timed_out
    throttled = ClientError({"Error": {"Code": "ThrottlingException"}}, "Converse")
    assert not map_boto_error(throttled).timed_out


# ---------------------------------------------------------------- what the user is told

def _hang_when_script_reaches_none(provider: FakeProvider) -> None:
    original = provider.complete

    async def complete(*args):
        if provider.script and provider.script[0] is None:
            await asyncio.sleep(5)
        return await original(*args)

    provider.complete = complete


def _timed_out_script() -> list:
    return [fake.tool_calls([route("complex"), ("ask_sql_agent", {"task": "count"})]),
            fake.tool_call("run_sql", {"sql": COUNT_SQL}),
            fake.tool_call("submit_result", {"answer": "There are 97 reconciliations.", "result_ids": ["r1"]}),
            None]  # the supervisor's next call hangs past the time limit


async def test_results_found_before_the_time_limit_reach_the_user(kb):
    orch, sql_p, resp_p, server, sink = make_orch(
        kb, _timed_out_script(), [writer("There are 97 account reconciliations.")], agent_max_seconds=1.0)
    _hang_when_script_reaches_none(sql_p)
    env = await orch.answer("Compare reconciliations", ALL)
    assert env.status == "partial" and env.answer == "There are 97 account reconciliations."
    assert env.debug.stop_reason == "max_seconds" and len(resp_p.calls) == 1
    assert any("ran out of time" in n and "incomplete" in n for n in env.notices)
    facts = json.loads(resp_p.calls[0]["messages"][0].text.split("\n\n", 1)[1])
    assert facts["status"] == "partial" and facts["query_results"][0]["rows"] == [[97]]
    assert "There are 97 reconciliations." in facts["analyst_answer"]
    assert sink.events[-1].payload["stop_reason"] == "max_seconds"
    saved = [e for e in sink.events if e.name == "unfinished"]
    assert [(e.type, e.payload["input"]) for e in saved] == [("tool_call", "max_seconds")]


async def test_findings_are_shown_when_the_writer_also_fails(kb):
    orch, sql_p, resp_p, server, sink = make_orch(
        kb, _timed_out_script(), [LLMError("down", retryable=False)], agent_max_seconds=1.0)
    _hang_when_script_reaches_none(sql_p)
    env = await orch.answer("Compare reconciliations", ALL)
    assert env.status == "partial" and env.answer.startswith("I ran out of time")
    assert "There are 97 reconciliations." in env.answer and "Partial answer" not in env.answer
    assert env.debug.unsupported_numbers == []


async def test_nothing_found_gives_a_clear_reply_without_another_model_call(kb):
    orch, sql_p, resp_p, server, sink = make_orch(
        kb, [fake.tool_calls([route("complex")]), None], [], agent_max_seconds=1.0)
    _hang_when_script_reaches_none(sql_p)
    env = await orch.answer("Compare everything with everything", ALL)
    assert env.status == "partial" and env.debug.stop_reason == "max_seconds" and resp_p.calls == []
    assert env.answer.startswith("I ran out of time") and "narrower question" in env.answer
    assert env.tables == [] and "Partial answer" not in env.answer


async def test_a_message_too_long_to_process_says_so(kb):
    orch, sql_p, resp_p, server, sink = make_orch(kb, [], [], request_max_tokens=50)
    env = await orch.answer("How many reconciliations? " * 100, ALL)
    assert env.status == "failed" and "too long" in env.answer and env.debug.stop_reason == "too_large"
    assert sql_p.calls == [] and server.queries == []


async def test_the_model_cannot_mark_its_own_answer_unfinished(kb):
    orch, sql_p, resp_p, server, sink = make_orch(
        kb, [fake.tool_calls([route("complex")]),
             fake.tool_call("submit_result", {"status": "answered", "answer": "Nothing to count.", "write": False,
                                              "unfinished": "max_seconds"})],
        [writer("Nothing to count.")])
    env = await orch.answer("Count nothing", ALL)
    assert env.status == "answered" and env.debug.stop_reason == "" and len(resp_p.calls) == 1


async def test_trimming_never_changes_what_the_number_check_reads(make_ctx):
    stored = SqlResult(result_id="r1", columns=["n"], rows=[[97]], row_count=1)
    ctx = make_ctx(trim_request_tokens=1500)
    ctx.extras[RESULTS_KEY] = {"r1": stored}

    @tool("get_glossary", "Fails.", {"type": "object", "properties": {}})
    async def failing(args, tctx):
        raise ToolError("error " + BIG)

    provider = FakeProvider([fake.tool_call("get_glossary", call_id="1"), fake.tool_call("get_glossary", call_id="2"),
                             fake.text("done")])
    await run_loop(llm=handle(provider), system="s", messages=[Message.user("q")], tools=[failing], ctx=ctx, agent="a",
                   max_steps=5)
    assert ctx.extras[RESULTS_KEY] == {"r1": stored} and stored.rows == [[97]]
    assert TextBlock(text="q") in provider.calls[2]["messages"][0].content
