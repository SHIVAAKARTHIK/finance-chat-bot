"""SHOW_SOURCE and SHOW_HOW_CALCULATED control what the chat UI shows, for new replies and history."""
from __future__ import annotations

from finchat_agents.agents.orchestrator import AnswerDebug, AnswerEnvelope
from finchat_agents.config import Settings
from finchat_agents.integration.backend import history_body
from finchat_agents.integration.ui_contract import to_ui_body

LABELS = {"ap": "Accounts payable"}


def data_answer(how: str = "Counted open invoices.") -> AnswerEnvelope:
    env = AnswerEnvelope(status="answered", answer="- 1,556 invoices are open.", how_calculated=how)
    env.debug = AnswerDebug(tables_used=["x.gold.fact_ap_invoices"], domains=["ap"])
    return env


def body(env, **flags):
    return to_ui_body(env, query="q", user_id="u", session_id=None, domain_labels=LABELS, **flags)


def test_both_are_shown_by_default():
    s = Settings(_env_file=None)
    assert s.show_source and s.show_how_calculated
    b = body(data_answer())
    assert b["source_used"] == "Accounts payable" and b["source"] is not None
    assert b["source_message"] == "Counted open invoices." and b["explanation"]["calculation_steps"]


def test_a_data_answer_without_a_calculation_text_still_shows_one():
    assert body(data_answer(how=""))["source_message"] == "Based on Accounts payable data."


def test_false_hides_them():
    b = body(data_answer(), show_source=False, show_how_calculated=False)
    assert b["source_used"] is None and b["source_label"] is None and b["source"] is None
    assert b["source_message"] is None and b["explanation"]["calculation_steps"] == []


def test_an_answer_without_data_has_neither():
    b = body(AnswerEnvelope(status="answered", answer="- Hello!"))
    assert b["source_used"] is None and b["source_message"] is None


def test_history_follows_the_same_settings():
    row = {"answer_text": "- 1,556 invoices are open.\n\nHow this was calculated: Counted.", "domain": "ap",
           "status": "answered"}
    shown = history_body([row], LABELS)[0]
    assert shown["source_used"] == "Accounts payable" and "How this was calculated" in shown["answer"]
    hidden = history_body([row], LABELS, show_source=False, show_how_calculated=False)[0]
    assert hidden["source_used"] is None and hidden["answer"] == "- 1,556 invoices are open."
