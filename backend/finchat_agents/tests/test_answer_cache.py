"""Same question, same answer: asked again (any wording, case, filler words) the answer is the stored one."""
from __future__ import annotations

import pytest

from finchat_agents.agents.answer_cache import AnswerCache, question_key
from finchat_agents.llm import fake

from .test_agents import ALL, COUNT_SQL, kb, make_orch, route, writer  # noqa: F401


@pytest.mark.parametrize("a, b", [
    ("What is the revenue of Legal entity 228?", "revenue for legal entity 228"),
    ("what is the REVENUE of company 228", "Give me the revenue of entity 228, please!"),
    ("Show me the revenues of entity 228", "entity 228 revenue"),
])
def test_rewordings_share_a_key(a, b):
    assert question_key(a) == question_key(b)


@pytest.mark.parametrize("a, b", [
    ("revenue of entity 228", "revenue of entity 214"),
    ("revenue of entity 228", "total revenue of entity 228"),
    ("revenue 2024", "revenue 2025"),
    ("revenue of entity 228", "expenses of entity 228"),
])
def test_different_questions_have_different_keys(a, b):
    assert question_key(a) != question_key(b)


def test_cache_expires_and_is_off_at_zero():
    now = [0.0]
    c = AnswerCache(10, clock=lambda: now[0])
    k = c.key("revenue 228", ("r", ("*",), False), None)
    c.put(k, {"answer": "x"})
    assert c.get(k) == {"answer": "x"}
    now[0] = 11
    assert c.get(k) is None
    assert AnswerCache(0).key("revenue 228", (), None) is None


async def test_the_same_question_gets_the_same_answer_without_new_work(kb):  # noqa: F811
    q1 = "How many account reconciliations are there?"
    sql_script = [fake.tool_calls([route("simple_data", q1)]),
                  fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."}),
                  fake.tool_calls([route("simple_data", "reconciliations count")])]  # the second question is only routed
    orch, sql_p, resp_p, server, sink = make_orch(kb, sql_script, [writer("There are 97 reconciliations.")])
    first = await orch.answer(q1, ALL)
    assert first.status == "answered" and not first.debug.cache_hit
    queries, calls = len(server.queries), len(sql_p.calls) + len(resp_p.calls)
    second = await orch.answer("how many account reconciliations are there", ALL)
    assert second.status == "answered" and second.debug.cache_hit
    assert second.answer == first.answer and second.how_calculated == first.how_calculated
    assert len(server.queries) == queries and len(sql_p.calls) + len(resp_p.calls) == calls + 1  # one routing call, no data work
    assert second.message_id != first.message_id and second.debug.sql == first.debug.sql


async def test_a_different_access_scope_does_not_share_answers(kb):  # noqa: F811
    from finchat_agents.access import Role, UserAccess

    other = UserAccess(user_id="o", role=Role(name="gl_only", domains=["gl"]))
    q1 = "How many account reconciliations are there?"
    sql_script = [fake.tool_calls([route("simple_data", q1)]), fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."})]
    orch, *_ = make_orch(kb, sql_script, [writer("There are 97 reconciliations.")])
    await orch.answer(q1, ALL)
    key_all = next(iter(orch.answer_cache._items))
    assert key_all[1][0] == "finance_all" and other.role.name not in key_all[1]
