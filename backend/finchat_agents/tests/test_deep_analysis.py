"""Deep analysis (DEEP_ANALYSIS=true): complex questions go to one agent that has the data tools itself."""
from __future__ import annotations

import pytest

from finchat_agents.agents.deep_analysis import NAME, add_number_check
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake
from text2sql_kit.runtime.engine import FINISH_CHECKS, MAX_CORRECTIONS, finish_correction

from .test_agents import ALL, COUNT_SQL, make_orch, route, writer


@pytest.fixture(scope="module")
def kb():
    return Knowledge.load()


Q = "Why did the number of account reconciliations change?"


def finish(answer, status="answered", **kw):
    return fake.tool_call("submit_result", {"status": status, "answer": answer, **kw}, call_id=f"f{abs(hash(answer)) % 999}")


def starts(sink):
    return [e.agent for e in sink.events if e.type == "agent_start"]


async def test_a_complex_question_is_answered_by_the_agent_with_the_tools(kb):
    orch, sql_p, _, server, sink = make_orch(
        kb, [fake.tool_calls([route("complex")]), fake.tool_call("run_sql", {"sql": COUNT_SQL}),
             finish("There are 97 reconciliations.", result_ids=["r1"])],
        [writer("There are 97 reconciliations.")], deep_analysis=True)
    env = await orch.answer(Q, ALL)
    assert env.status == "answered" and "97" in env.answer and env.debug.mode == "deep" and len(server.queries) == 1
    assert NAME in starts(sink) and not {"supervisor", "sql_agent", "analyst_agent", "catalog_agent"} & set(starts(sink))
    offered = set(sql_p.calls[1]["tools"])
    assert {"run_sql", "search_tables", "describe_table", "get_join_path", "calculate", "ask_action_agent", "submit_result"} <= offered
    assert "ask_sql_agent" not in offered


async def test_a_number_that_is_not_in_the_data_goes_back_to_be_corrected(kb):
    orch, sql_p, _, _, sink = make_orch(
        kb, [fake.tool_calls([route("complex")]), fake.tool_call("run_sql", {"sql": COUNT_SQL}),
             finish("There are 97, up from 81234 last year."), finish("There are 97 reconciliations.")],
        [writer("There are 97 reconciliations.")], deep_analysis=True)
    env = await orch.answer(Q, ALL)
    assert env.status == "answered" and "81234" not in env.answer and not env.debug.unsupported_numbers
    rows = [e for e in sink.events if e.name == "finish_check"]
    assert len(rows) == 1 and "81234" in rows[0].payload["output"]
    assert "81234" in str(sql_p.calls[3]["messages"][-1]) and "Not accepted yet" in str(sql_p.calls[3]["messages"][-1])


@pytest.mark.parametrize("kind, on", [("complex", False), ("workflow", True)])
async def test_off_or_a_workflow_keeps_the_supervisor(kb, kind, on):
    orch, _, _, _, sink = make_orch(kb, [fake.tool_calls([route(kind)]), finish("Nothing to report.")],
                                    [writer("Nothing to report.")], deep_analysis=on)
    await orch.answer(Q, ALL)
    assert "supervisor" in starts(sink) and NAME not in starts(sink)


async def test_the_check_gives_up_after_a_few_corrections_and_skips_questions_back(make_ctx):
    ctx = make_ctx()
    add_number_check(ctx, ["total for 2026"])
    bad = {"status": "answered", "answer": "It was 555.5 in 2026."}
    seen = [await finish_correction(ctx, NAME, 1, bad) for _ in range(MAX_CORRECTIONS + 1)]
    assert all("555.5" in s and "2026" not in s for s in seen[:-1]) and seen[-1] is None
    assert ctx.extras[FINISH_CHECKS][NAME]({"status": "clarification", "answer": "555.5?"}) is None
    assert await finish_correction(ctx, "supervisor", 1, bad) is None  # only the agent that asked for it


def test_it_is_off_by_default_and_follows_the_guardrails(kb):
    from finchat_agents.config import Settings
    from finchat_agents.guardrails.loader import AUDIENCE

    assert Settings(_env_file=None).deep_analysis is False and AUDIENCE[NAME] == AUDIENCE["supervisor"]
