"""A question that needs personal data gets a plain "personal data cannot be shown" reply, not "no data found"."""
from __future__ import annotations

import pytest

from finchat_agents.agents.orchestrator import AnswerEnvelope, _personal_data_outcome
from finchat_agents.guardrails.replies import PERSONAL_DATA_NOTICE, PERSONAL_DATA_TEXT
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.runtime.tools import PII_REFUSED_KEY, RunContext
from finchat_agents.tools.run_sql import RESULTS_KEY
from finchat_agents.tools.sql_guard import PiiRefusal, guard_sql
from finchat_agents.tracing import MemorySink, Tracer

from .test_data_tools import ALL, PII

TABLE = "lakehouse_mvpai.gold.vw_access_review"


@pytest.fixture(scope="module")
def kb():
    return Knowledge.load()


def test_the_access_review_table_is_searchable(kb):
    assert kb.resolve_table("gold.vw_access_review").meta.domain == "controls"


def test_grouping_by_a_person_is_a_personal_data_refusal(kb):
    with pytest.raises(PiiRefusal):
        guard_sql(f"SELECT MANAGER, COUNT(DISTINCT REPORTEE_EMAIL) AS n FROM {TABLE} GROUP BY MANAGER", kb, ALL, 100)
    # a role allowed to see personal data may group by it; a plain count is fine for everyone
    guard_sql(f"SELECT MANAGER, COUNT(DISTINCT REPORTEE_EMAIL) AS n FROM {TABLE} GROUP BY MANAGER", kb, PII, 100)
    guard_sql(f"SELECT COUNT(DISTINCT REPORTEE_EMAIL) AS n FROM {TABLE}", kb, ALL, 100)


def _ctx(**extras):
    ctx = RunContext(tracer=Tracer([MemorySink()]))
    ctx.extras.update(extras)
    return ctx


def test_no_result_because_of_personal_data_gets_the_fixed_reply():
    env = AnswerEnvelope(status="answered", answer="I could not find manager data.")
    _personal_data_outcome(env, _ctx(**{PII_REFUSED_KEY: True}))
    assert (env.status, env.answer) == ("declined", PERSONAL_DATA_TEXT)


def test_a_partial_answer_keeps_its_result_and_gets_a_notice():
    env = AnswerEnvelope(status="answered", answer="There are 13 direct reports in total.")
    _personal_data_outcome(env, _ctx(**{PII_REFUSED_KEY: True, RESULTS_KEY: {"r1": object()}}))
    assert env.answer == "There are 13 direct reports in total." and PERSONAL_DATA_NOTICE in env.notices


def test_nothing_changes_without_a_personal_data_refusal():
    env = AnswerEnvelope(status="answered", answer="97 reconciliations.")
    _personal_data_outcome(env, _ctx())
    assert env.answer == "97 reconciliations." and env.notices == []
