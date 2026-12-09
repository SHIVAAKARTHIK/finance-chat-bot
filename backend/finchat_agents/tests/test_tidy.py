"""Leaked tool-call markup is repaired and answers are bullet points, in code (fake models)."""
from __future__ import annotations

import pytest

from finchat_agents.agents.orchestrator import AnswerEnvelope
from finchat_agents.agents.tidy import bulletize, split_leaked, strip_tags, tidy_envelope
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.llm import fake

from .test_agents import ALL, COUNT_SQL, make_orch, route


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


LEAK = (
    "Total for the entity is about 97 as a cumulative figure.</answer>\n"
    '<parameter name="how_calculated">Taken from the fallback ledger totals.</how_calculated>\n'
    '<parameter name="suggestions">["Can you confirm this figure?", "Show it by year?"]</how_calculated>'
)


# ---------------------------------------------------------------- leaked markup

def test_leaked_fields_are_split_out_of_the_answer():
    answer, how, suggestions = split_leaked(LEAK)
    assert answer == "Total for the entity is about 97 as a cumulative figure."
    assert how == "Taken from the fallback ledger totals."
    assert suggestions == ["Can you confirm this figure?", "Show it by year?"]


def test_leaked_answer_parameter_is_used_when_nothing_comes_before_it():
    answer, how, _ = split_leaked('<parameter name="answer">The count is 97.</parameter><parameter name="how_calculated">Counted.</parameter>')
    assert (answer, how) == ("The count is 97.", "Counted.")


def test_plain_text_and_ordinary_symbols_are_untouched():
    for text in ("Variance is <5% of budget and revenue > cost.", "Amounts <1,000 are ignored.", "Net income (US GAAP): 97"):
        assert split_leaked(text) == (text, "", [])
        assert strip_tags(text) == text


def test_stray_tags_are_removed():
    assert strip_tags("Done </answer> now <parameter name=\"x\">") == "Done now"


# ---------------------------------------------------------------- bullet points

def test_paragraphs_become_bullets_one_per_sentence():
    text = "Revenue is 97 for the entity. It covers all periods.\n\nIt excludes tax."
    assert bulletize(text) == "- Revenue is 97 for the entity.\n- It covers all periods.\n- It excludes tax."


def test_existing_lists_tables_and_headings_are_kept():
    text = "Summary:\n- one\n- two\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n1. first\n2. second\n# Title"
    assert bulletize(text) == text


def test_abbreviations_and_numbers_do_not_split_sentences():
    assert bulletize("Reported under U.S. GAAP at 3.5 million.") == "- Reported under U.S. GAAP at 3.5 million."


def test_the_general_knowledge_label_stays_first_on_its_own_line():
    out = bulletize("General knowledge: IFRS 16 is the leases standard. It applies from 2019.")
    assert out == "General knowledge:\n- IFRS 16 is the leases standard.\n- It applies from 2019."
    assert out.startswith("General knowledge:")


def test_code_blocks_are_not_changed():
    text = "```\nplain line\n```"
    assert bulletize(text) == text


def envelope(**kw) -> AnswerEnvelope:
    return AnswerEnvelope(**kw)


@pytest.mark.parametrize("status", ["declined", "failed", "clarification"])
def test_fixed_replies_and_questions_are_not_turned_into_bullets(status):
    env = envelope(status=status, answer="Which company do you mean?")
    tidy_envelope(env)
    assert env.answer == "Which company do you mean?"


def test_options_keep_the_question_plain():
    env = envelope(status="answered", answer="Which period?", options=["A", "B"])
    tidy_envelope(env)
    assert env.answer == "Which period?"


def test_envelope_moves_leaked_parts_into_their_fields():
    env = envelope(status="answered", answer=LEAK)
    tidy_envelope(env)
    assert env.answer == "- Total for the entity is about 97 as a cumulative figure."
    assert env.how_calculated == "Taken from the fallback ledger totals."
    assert env.suggestions == ["Can you confirm this figure?", "Show it by year?"]
    assert "<" not in env.answer + env.how_calculated + "".join(env.suggestions)


def test_envelope_keeps_its_own_fields_when_markup_leaks_again():
    env = envelope(status="answered", answer=LEAK, how_calculated="Counted all records.", suggestions=["Show by entity?"])
    tidy_envelope(env)
    assert env.how_calculated == "Counted all records." and env.suggestions == ["Show by entity?"]


# ---------------------------------------------------------------- through the whole app

async def test_a_writer_that_leaks_markup_still_gives_a_clean_bulleted_answer(kb):
    leaked = fake.tool_call("submit_result", {"answer": LEAK.replace("about 97", "97"), "how_calculated": ""})
    orch, *_ = make_orch(
        kb,
        [fake.tool_calls([route("simple_data")]),
         fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted all account reconciliations."})],
        [leaked],
    )
    env = await orch.answer("How many account reconciliations are there?", ALL)
    assert env.status == "answered"
    assert env.answer.startswith("- ") and "<" not in env.answer and "parameter" not in env.answer
    assert "fallback ledger" in env.how_calculated and env.suggestions[0] == "Can you confirm this figure?"


async def test_general_answers_are_bullets_and_keep_the_label(kb):
    orch, *_ = make_orch(kb, [fake.tool_calls([route("general", "What is IFRS 16?")])],
                         [fake.text("General knowledge: IFRS 16 is the leases standard. It applies from 2019.")])
    env = await orch.answer("What is IFRS 16?", ALL)
    assert env.answer == "General knowledge:\n- IFRS 16 is the leases standard.\n- It applies from 2019."


def test_prompts_ask_for_bullets_and_no_markup():
    from finchat_agents.agents.specialists import load_prompt

    writer, knowledge = load_prompt("answer_writer"), load_prompt("knowledge")
    assert "bullet points" in writer and "never write tags" in writer
    assert "bullet points" in knowledge and "paragraphs" in knowledge


# ---- greetings and failed fast-path queries -------------------------------------------------------------------------

import pytest as _pytest

from finchat_agents.agents import greeting as _greeting


@_pytest.mark.parametrize("text, kind", [
    ("Hi", "greeting"), ("hi!", "greeting"), ("Hello there", "greeting"), ("hey", "greeting"), ("Good morning", "greeting"),
    ("thanks", "thanks"), ("Thank you!", "thanks"), ("bye", "farewell"), ("good night", "farewell"),
    ("hi what is revenue", ""), ("hello, show net income for 214", ""), ("his", ""), ("", ""),
    ("thanks for nothing, now list all tables", ""),
])
def test_only_a_bare_greeting_is_a_greeting(text, kind):
    assert _greeting.kind(text) == kind


def test_the_greeting_reply_is_finance_and_bullets():
    out = _greeting.reply("greeting")
    assert out.startswith("- Hello! I can answer questions about your finance data, and general questions about finance.") and all(line.startswith("- ") for line in out.splitlines())


# ---- one number format ----------------------------------------------------------------------------------------------

from finchat_agents.agents.tidy import standardise_numbers as _std


@_pytest.mark.parametrize("text, expected", [
    ("Revenue is 5.4M.", "Revenue is 5,400,000."),
    ("540000, 540k and 0.54 million", "540,000, 540,000 and 540,000"),
    ("$1.98 million and 3.2 billion", "$1,980,000 and 3,200,000,000"),
    ("Total 1,981,646.00 and 1234.5", "Total 1,981,646 and 1,234.5"),
    ("In 2025 (FY2025) up 12.5% from 11 entities", "In 2025 (FY2025) up 12.5% from 11 entities"),
    ("account 109010 and entity 10001 on 2025-12 or 12/09/2026", "account 109010 and entity 10001 on 2025-12 or 12/09/2026"),
    ("12 m deep", "12 m deep"),
    ("The asset is 14,235 days old.", "The asset is 39 years old."),
    ("about 14,235 days (39 years)", "about 39 years"),
    ("overdue by 30 days and 400 days", "overdue by 30 days and 400 days"),
    ("", ""),
])
def test_amounts_and_long_periods_have_one_format(text, expected):
    assert _std(text) == expected


def test_standardising_leaves_fixed_replies_and_is_repeatable():
    from finchat_agents.agents.orchestrator import AnswerEnvelope
    from finchat_agents.agents.tidy import standardise_envelope

    declined = AnswerEnvelope(status="declined", answer="You may ask 5.4M questions")
    standardise_envelope(declined)
    assert declined.answer == "You may ask 5.4M questions"
    env = AnswerEnvelope(status="answered", answer="- Revenue is 5.4M", suggestions=["Is 540000 high?"])
    standardise_envelope(env)
    standardise_envelope(env)
    assert env.answer == "- Revenue is 5,400,000" and env.suggestions == ["Is 540,000 high?"]
