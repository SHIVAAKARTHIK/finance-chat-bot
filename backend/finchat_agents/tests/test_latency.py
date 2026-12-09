"""Latency: a backup for a silent wording model, visible retries, a bounded table search and a ready start for the SQL
agent. Fake providers and a fake MCP server only."""
from __future__ import annotations

import time
from dataclasses import replace

import pytest

from finchat_agents.agents.orchestrator import Orchestrator
from finchat_agents.config import Settings
from finchat_agents.llm.factory import response_model
from finchat_agents.agents.specialists import SQL_SCHEMA, build_sql_agent, likely_tables
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.llm import fake
from finchat_agents.llm.fake import FakeProvider
from finchat_agents.llm.gpt_oss_bedrock import GptOssBedrockProvider
from finchat_agents.llm.types import LLMError, Message, ModelHandle
from finchat_agents.runtime.llm_call import traced_complete
from finchat_agents.runtime.loop import run_loop
from finchat_agents.runtime.tools import RunContext
from finchat_agents.tools import build_data_tools

from .conftest import add_tool, handle
from .fakes import make_deps
from .test_agents import ALL, COUNT_SQL, make_orch, route, writer

ANSWER_SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def pair(first: FakeProvider, second: FakeProvider, wait: float = 0.05):
    return replace(handle(first, "wording-model"), backup=handle(second, "backup-model"), attempt_timeout=wait)


async def ask(llm, ctx: RunContext):
    return await traced_complete(llm, ctx, agent="answer_writer", step=1, system="s", messages=[Message.user("q")],
                                 tools=[], retry_base_delay=0.001)


def calls(sink):
    return [(e.name, e.status) for e in sink.events if e.type == "llm_call"]


async def test_a_silent_model_is_replaced_by_its_backup(make_ctx, sink):
    first, second = FakeProvider([fake.text("late")], delay=30), FakeProvider([fake.text("from backup")])
    ctx = make_ctx()
    started = time.monotonic()
    result = await ask(pair(first, second), ctx)
    assert result.text == "from backup" and time.monotonic() - started < 5
    assert calls(sink) == [("wording-model", "error"), ("backup-model", "ok")]
    assert ctx.counters.llm_calls == 1 and list(ctx.counters.models) == ["backup-model"]


async def test_a_failing_model_is_tried_once_before_the_backup(make_ctx, sink):
    first = FakeProvider([LLMError("busy", retryable=True)])
    result = await ask(pair(first, FakeProvider([fake.text("ok")]), wait=5), make_ctx())
    assert result.text == "ok" and len(first.calls) == 1


async def test_a_healthy_model_never_uses_the_backup(make_ctx, sink):
    second = FakeProvider([])
    result = await ask(pair(FakeProvider([fake.text("quick")]), second, wait=5), make_ctx())
    assert result.text == "quick" and second.calls == [] and calls(sink) == [("wording-model", "ok")]


async def test_when_both_fail_the_error_reaches_the_caller(make_ctx, sink):
    llm = pair(FakeProvider([LLMError("no", retryable=False)]), FakeProvider([LLMError("also no", retryable=False)]))
    with pytest.raises(LLMError, match="also no"):
        await ask(llm, make_ctx())


async def test_the_first_model_leaves_time_for_the_backup(make_ctx, sink):
    first, second = FakeProvider([fake.text("late")], delay=30), FakeProvider([fake.text("in time")])
    result = await ask(pair(first, second, wait=60), make_ctx(max_seconds=1.0))
    assert result.text == "in time"


async def test_a_retried_call_is_visible_in_the_log(make_ctx, sink):
    provider = FakeProvider([LLMError("read timed out", retryable=True, timed_out=True), fake.text("second time")])
    await ask(handle(provider, "slow-model"), make_ctx())
    notes = [e for e in sink.events if e.name == "llm_retry"]
    assert len(notes) == 1 and notes[0].payload["input"] == "slow-model" and "timed out" in notes[0].payload["output"]


@pytest.mark.parametrize("wait, expected", [(0.05, "- There are 97 account reconciliations."), (0.0, None)])
async def test_an_answer_still_arrives_when_the_wording_model_hangs(kb, wait, expected):
    sql_script = [fake.tool_calls([route("simple_data")]),
                  fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."}),
                  writer("There are 97 account reconciliations.")]
    orch, sql_p, resp_p, _, _ = make_orch(kb, sql_script, [writer("never arrives")], answer_timeout_seconds=wait,
                                          agent_max_seconds=2.0)
    resp_p.delay = 30
    env = await orch.answer("How many account reconciliations are there?", ALL)
    if expected:
        assert env.status == "answered" and env.answer == expected and len(sql_p.calls) == 3
    else:  # switched off: no backup is called
        assert env.answer != "never arrives" and len(sql_p.calls) == 2


async def test_claude_writes_the_answer_by_default(kb):
    assert Settings(_env_file=None).answer_model == "claude"
    sql_script = [fake.tool_calls([route("simple_data")]),
                  fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."}),
                  writer("There are 97 account reconciliations.")]
    orch, sql_p, resp_p, _, _ = make_orch(kb, sql_script, [], answer_model="claude")
    env = await orch.answer("How many account reconciliations are there?", ALL)
    assert env.status == "answered" and len(sql_p.calls) == 3 and resp_p.calls == []
    assert orch.writer.agent.llm is orch.sql_llm and orch.knowledge_agent.llm is orch.sql_llm
    assert orch.response_llm.model == "gptoss-fake"  # summaries and titles stay where they were


def test_gpt_oss_can_still_write_the_answers(kb):
    orch = make_orch(kb, [], [], answer_model="gpt-oss")[0]
    assert orch.writer.agent.llm is orch.response_llm and orch.response_llm.backup is orch.sql_llm


async def test_the_last_step_asks_for_the_report(make_ctx):
    script = [fake.tool_call("add", {"a": 1, "b": 2}), fake.tool_call("add", {"a": 2, "b": 2}),
              fake.tool_call("submit_result", {"answer": "found"})]
    provider = FakeProvider(script)
    from finchat_agents.llm.types import ToolSpec

    result = await run_loop(llm=handle(provider), system="s", messages=[Message.user("q")], tools=[add_tool],
                            ctx=make_ctx(), agent="catalog_agent", max_steps=3,
                            finish_tool=ToolSpec(name="submit_result", description="d", input_schema=ANSWER_SCHEMA))
    seen = [str(c["messages"][-1].model_dump()) for c in provider.calls]
    assert ["This is your last step" in s for s in seen] == [False, False, True]
    assert result.status == "final" and result.data == {"answer": "found"}


def test_the_table_search_is_bounded(kb):
    orch = make_orch(kb, [], [], catalog_max_steps=4)[0]
    assert orch.catalog_agent.max_steps == 4
    assert "Search at most twice" in orch.catalog_agent.system_prompt.replace("\n", " ")


async def test_the_sql_agent_starts_with_the_likely_tables_of_the_users_areas(kb):
    deps, _ = make_deps(kb=kb)
    agent = build_sql_agent(handle(FakeProvider([])), build_data_tools(deps), kb)
    task = "How many fixed assets are there in each asset class?"
    parts = agent.more_context(task, None)
    assert parts[0].startswith("Likely tables") and "lakehouse_mvpai." in parts[0]
    allowed = {kb.tables[t].meta.fqn for t in kb.searchable(["recon"])}
    named = [line.split(": ")[0][2:] for line in likely_tables(kb, task, ["recon"]).splitlines()[1:]]
    assert set(named) <= allowed
    assert "sql" not in SQL_SCHEMA["properties"]  # the query is recorded by run_sql; the agent does not write it again


def test_the_wording_model_keeps_its_connection_alive():
    pytest.importorskip("boto3")
    provider = GptOssBedrockProvider("us-east-1", timeout=5.0)
    assert provider._boto_client().meta.config.tcp_keepalive is True


@pytest.mark.parametrize("name, provider", [("us.anthropic.claude-sonnet-5", "ClaudeBedrockProvider"),
                                            ("openai.gpt-oss-120b-1:0", "GptOssBedrockProvider")])
def test_the_response_model_follows_its_id(name, provider):
    handle_ = response_model(Settings(_env_file=None, bedrock_model_response=name))
    assert type(handle_.provider).__name__ == provider and handle_.model == name


def test_a_claude_id_with_the_anthropic_api_uses_an_api_model_name():
    s = Settings(_env_file=None, claude_provider="anthropic_api", anthropic_api_key="sk-test-not-real",
                 bedrock_model_response="us.anthropic.claude-sonnet-5")
    result = response_model(s)
    assert type(result.provider).__name__ == "ClaudeApiProvider" and result.model == s.anthropic_model_sql


def test_a_claude_response_model_gets_no_backup(kb):
    deps, _ = make_deps(kb=kb)
    claude = ModelHandle(FakeProvider([]), "us.anthropic.claude-sonnet-5")
    orch = Orchestrator(deps=deps, sql_llm=handle(FakeProvider([]), "claude-fake"), response_llm=claude)
    assert orch.response_llm.backup is None and orch.response_llm.model == claude.model
