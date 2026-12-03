"""The same question gets the same treatment: no words added by routing, one default source for revenue, and caveats
shown once. Fake models and a fake MCP server only."""
from __future__ import annotations

import pytest

from finchat_agents.agents.orchestrator import AnswerEnvelope, ConversationContext, Turn
from finchat_agents.agents.specialists import load_prompt
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.llm import fake
from finchat_agents.storage.records import final_message_row
from finchat_agents.tracing.events import utcnow

from .test_agents import ALL, COUNT_SQL, make_orch, route, writer

QUESTION = "How many account reconciliations are there?"
ADDED = "How many account reconciliations are there year to date?"


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


@pytest.mark.parametrize("conversation, expected", [
    (None, QUESTION),
    (ConversationContext(conversation_id="c"), QUESTION),
    (ConversationContext(conversation_id="c", turns=[Turn(question="Show them year to date", answer="97.")]), ADDED),
])
async def test_without_earlier_turns_the_question_stays_as_typed(kb, conversation, expected):
    script = [fake.tool_calls([route("simple_data", ADDED)]),
              fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."})]
    orch, sql_p, _, _, _ = make_orch(kb, script, [writer("There are 97 account reconciliations.")])
    env = await orch.answer(QUESTION, ALL, conversation)
    assert env.debug.standalone_question == expected
    assert sql_p.calls[1]["messages"][0].text.startswith(f"Question: {expected}")


def test_the_prompts_forbid_adding_words_and_repeating_caveats():
    supervisor = " ".join(load_prompt("supervisor").split())
    assert "A request that makes sense on its own is never rewritten" in supervisor
    assert "Never add a period" in supervisor and "Write the chosen topic" not in supervisor
    assert "do not repeat them in `answer`" in " ".join(load_prompt("answer_writer").split())


@pytest.mark.parametrize("question", [
    "What is the total revenue for legal entity with code 100?",
    "What is the total revenue for Northwind (100) legal entity?",
    "What is the total revenue of each company?",
])
def test_total_revenue_starts_from_the_business_summary_however_it_is_worded(kb, question):
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert tables[0] == "gold.manage_bus_kpi"
    assert "business_summary" in [c.id for c, _ in kb.concepts_for(question, ["*"], tables)]


def test_periods_and_breakdowns_stay_on_the_income_statement(kb):
    assert "gold.vw_income_statement" in kb.candidate_tables("What are revenue and net income by fiscal year?", ["*"], k=3)
    notes = " ".join(kb.notes_for(["gl"]).split())
    assert "use the business summary" in notes and "or broken down" in notes
    assert "never add a figure from another source" in notes


@pytest.mark.parametrize("notices, expected", [([], "97."), (["Latest load only."], "97.\n\nNote: Latest load only.")])
def test_history_keeps_the_notes_of_an_answer(notices, expected):
    env = AnswerEnvelope(conversation_id="c", message_id="m", status="answered", answer="97.", notices=notices)
    row = final_message_row(env, user_id="u", turn_index=1, question="q", created_at=utcnow(), completed_at=utcnow())
    assert row["answer_text"] == expected
