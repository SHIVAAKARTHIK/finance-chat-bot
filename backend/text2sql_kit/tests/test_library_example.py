"""The kit alone, in a project that is not the chatbot: real SQL on a real (SQLite) database, with a scripted model."""
from __future__ import annotations

import pytest

from text2sql_kit.access.rbac import Role, UserAccess
from text2sql_kit.examples.library.ask import build
from text2sql_kit.llm import fake
from text2sql_kit.llm.fake import FakeProvider
from text2sql_kit.testing import handle

SQL = ("SELECT branch, COUNT(*) AS overdue FROM library.silver.loans WHERE returned_on IS NULL AND due_date < DATE'2026-06-30' "
       "GROUP BY branch ORDER BY branch")
Q = "How many books are overdue per branch on 2026-06-30?"


@pytest.fixture(scope="module")
def bot():
    return build(llm=handle(FakeProvider([])))


def script(bot, *turns):
    bot.agent.llm = handle(FakeProvider(list(turns)))
    return bot.agent.llm.provider


def sql(text):
    return fake.tool_call("run_sql", {"sql": text})


def submit(answer, i="f1", **kw):
    return fake.tool_call("submit_result", {"status": "answered", "answer": answer, "result_ids": ["r1"], **kw}, call_id=i)


async def test_a_question_is_answered_from_the_data(bot):
    model = script(bot, sql(SQL), submit("North has 2 overdue books and South has 1."))
    a = await bot.ask(Q)
    assert a.status == "answered" and a.tables[0]["rows"] == [["North", 2], ["South", 1]] and not a.unsupported_numbers
    assert a.llm_calls == 2 and "library.silver.loans" in a.sql[0]
    first = model.calls[0]
    assert "overdue" in str(first["messages"]) and "branch" in first["system"] and "company" not in first["system"].lower()


async def test_a_wrong_number_goes_back_to_the_model(bot):
    script(bot, sql(SQL), submit("There are 57 overdue books."), submit("There are 3 overdue books.", "f2"))
    assert (await bot.ask(Q)).answer == "There are 3 overdue books."


@pytest.mark.parametrize("bad, why", [
    ("DELETE FROM library.silver.loans", "read-only"), ("SELECT * FROM library.silver.salaries", "not in the catalog"),
    ("SELECT loan_id FROM library.silver.loans; DROP TABLE loans", "")])
async def test_the_guards_come_with_the_kit(bot, bad, why):
    model = script(bot, sql(bad), submit("Not possible.", status="declined"))
    a = await bot.ask("Do something bad")
    assert a.status == "declined" and a.sql == [] and why.lower() in str(model.calls[1]["messages"]).lower()


async def test_personal_data_is_masked_and_areas_are_respected(bot):
    model = script(bot, sql("SELECT full_name, age_group FROM library.silver.members"), submit("Names are not available."))
    await bot.ask("List the members")
    assert "Example" not in str(model.calls[1]["messages"])
    model = script(bot, sql(SQL), submit("No access.", status="declined"))
    a = await bot.ask(Q, user=UserAccess(user_id="u", role=Role(name="other", domains=["finance_team"])))
    assert a.sql == [] and "access denied" in str(model.calls[1]["messages"]).lower()


def test_the_example_knowledge_is_valid(bot):
    errors, _ = bot.knowledge.validate()
    assert errors == [] and sorted(bot.knowledge.tables) == ["silver.loans", "silver.members"]
    assert [j.id for j in bot.knowledge.join_path("silver.loans", "silver.members")] == ["loan_to_member"]


def test_settings_cannot_change_after_the_kit_has_read_them():
    from text2sql_kit.config import KitSettings, use_settings

    with pytest.raises(RuntimeError, match="one project per process"):
        use_settings(KitSettings())


async def test_the_library_questions_are_scored_in_the_standard_format(bot, tmp_path):
    from text2sql_kit.evaluation.records import EvalRecord
    from text2sql_kit.evaluation.runner import write_reports
    from text2sql_kit.examples.library.evaluate import evaluate

    right, refused = submit("North has 2 overdue books and South has 1."), submit("There is no data about salaries.", status="declined")
    wrong = submit("North has 2 overdue books and South has 1. Shown for Example Street 99.")
    script(bot, sql(SQL), right, refused, sql(SQL), submit("There are 0 overdue books.", result_ids=[]), wrong, refused)
    run = await evaluate(bot, repeat=2)
    assert [r.result for r in run.records][:2] == ["correct", "correct"] and run.records[1].status == "declined"
    s = run.summary
    assert (s.questions, s.scored, s.industry, s.kit_version, s.engine) == (4, 4, "library", "0.1.0", "own") and s.typical_seconds >= 0
    assert len({r.run_id for r in run.records}) == 1 and all(r.format == 1 for r in run.records)
    shared = "".join(p.read_text(encoding="utf-8-sig") for p in write_reports(run, tmp_path) if not p.name.startswith("details"))
    assert "overdue_by_branch" in shared and "How many books" not in shared and "SELECT" not in shared and "North has" not in shared
    assert not {"question", "answer", "sql_text", "user_id"} & set(EvalRecord.model_fields)
