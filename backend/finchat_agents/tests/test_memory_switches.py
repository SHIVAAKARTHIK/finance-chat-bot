"""The chat memory switches: CONVERSATION_HISTORY_ENABLED, TURN_DIGEST_ENABLED, SUMMARY_PROVENANCE_ENABLED."""
from __future__ import annotations

import pytest

from finchat_agents.agents.specialists import load_prompt
from finchat_agents.api.service import ChatService, Identity
from finchat_agents.config import Settings
from finchat_agents.memory.context import OLD_FIGURES_NOTE, digest
from finchat_agents.memory.summary import ConversationSummarizer, TurnRecord, drop_untagged_figures
from finchat_agents.storage.aiops import AiopsStore
from finchat_agents.storage.writer import BackgroundWriter
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake
from text2sql_kit.llm.fake import FakeProvider
from text2sql_kit.llm.types import ModelHandle

from .test_agents import make_orch
from .test_memory import ACCESS, MemExecutor, fast_scripts, service_for

ME = Identity(user_id="obj-cfo")
LONG = "The total was 1,234,567 for the first group. " + "More words follow here. " * 40


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def executor(**conv):
    turns = [{"turn_index": i, "question_text": f"question {i}", "standalone_question": None, "answer_start": f"answer {i}: {LONG}"}
             for i in (1, 2, 3)]
    return MemExecutor(conversation={"conversation_id": "c1", "user_id": "obj-cfo", "turn_count": 3, **conv}, turns=turns)


async def first_prompt(kb, ex, **settings):
    svc, sql_p, summarizer = service_for(kb, ex, **settings)
    await svc.chat("How many account reconciliations are there?", ME, conversation_id="c1")
    await svc.writer.flush()
    return sql_p.calls[0]["messages"][0].text, summarizer


def test_defaults_keep_the_chat_as_it_was():
    f = Settings.model_fields
    assert f["conversation_history_enabled"].default is True
    assert not any(f[n].default for n in ("turn_digest_enabled", "summary_provenance_enabled"))


async def test_memory_on_and_off(kb):
    on, _ = await first_prompt(kb, executor(summary="Entities: X1", summary_through_turn=1))
    assert "question 3" in on and "Entities: X1" in on and OLD_FIGURES_NOTE not in on
    ex = executor(summary="Entities: X1", summary_through_turn=1)
    off, summarizer = await first_prompt(kb, ex, conversation_history_enabled=False, summary_token_threshold=1)
    assert "question 3" not in off and "Entities: X1" not in off
    assert summarizer.calls == [] and ex.updates() == []  # no summary is written
    assert any(4 in s[1].values() for s in ex.merges("finance_chat_messages"))


async def test_memory_off_still_never_opens_another_users_conversation(kb):
    svc, *_ = service_for(kb, executor(user_id="someone-else"), conversation_history_enabled=False)
    env = await svc.chat("How many account reconciliations are there?", ME, conversation_id="c1")
    assert env.conversation_id != "c1"


async def test_turn_digest_shortens_all_answers_but_the_last(kb):
    on, _ = await first_prompt(kb, executor(), turn_digest_enabled=True, turn_digest_chars=60)
    first, last = on.split("User: question 1")[1].split("User: question 2")[0], on.split("User: question 3")[1]
    assert "[shortened]" in first and len(first) < 120
    assert len(last) > 900 and "[shortened]" not in last
    assert on.index(OLD_FIGURES_NOTE) < on.index("question 1")


async def test_the_summary_still_gets_the_full_answers(kb):
    svc, *_ = service_for(kb, executor(), turn_digest_enabled=True, turn_digest_chars=60)
    loaded = await svc.load_context("c1", "obj-cfo")
    assert all(len(t.answer) > 900 for t in loaded.unsummarised)


def test_digest_never_cuts_a_number_in_half():
    text = "The total was 1,234,567 for the first group."
    for chars in range(1, len(text)):
        cut = digest([TurnRecord(turn_index=1, question="q", answer=text), TurnRecord(turn_index=2, question="q")], chars)[0].answer
        assert "1,2" not in cut or "1,234,567" in cut


SUMMARY = """Topic: Fixed assets (turns 1-3)
Entities: 100
Key numbers:
- 1,200 [turn 2]: How many assets?
- 999: How many were there before?
Asked about: additions in 2025

Topic: Journals (turns 4-5)
Key numbers: 77 journals
Periods: Feb 25"""


def test_figures_without_their_turn_are_left_out():
    out = drop_untagged_figures(SUMMARY)
    assert "1,200 [turn 2]" in out and "999" not in out and "77" not in out
    assert "additions in 2025" in out and "Periods: Feb 25" in out and "Entities: 100" in out  # other lines are not touched
    assert out.count("Key numbers:") == 1  # an empty heading goes too


@pytest.mark.parametrize("on", [True, False])
async def test_summary_provenance_on_and_off(on):
    p = FakeProvider([fake.text(SUMMARY)])
    text = await ConversationSummarizer(ModelHandle(p, "m"), provenance=on).summarize(None, [TurnRecord(turn_index=1, question="q")])
    assert (load_prompt("summary_provenance") in p.calls[0]["system"]) is on
    assert (text == SUMMARY) is not on


async def test_the_service_passes_the_switch_on(kb):
    s, r = fast_scripts()
    orch, *_ = make_orch(kb, s, r, summary_provenance_enabled=True)
    svc = ChatService(orch, ACCESS, store=AiopsStore(executor()), writer=BackgroundWriter())
    assert svc.summarizer.provenance
    assert OLD_FIGURES_NOTE in (await svc.load_context("c1", "obj-cfo")).context.as_text()
