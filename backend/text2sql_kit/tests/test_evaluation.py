"""Judging an outcome and summing up a run."""
from __future__ import annotations

from decimal import Decimal

import pytest

from text2sql_kit.evaluation.records import Labels
from text2sql_kit.evaluation.reference import Reference
from text2sql_kit.evaluation.runner import Case, Outcome, judge, load_cases, run_cases, to_markdown

REF = Reference(numbers=[Decimal(10), Decimal(20)], rows=2)
CASE = Case(id="a", question="How many?")


@pytest.mark.parametrize("answer, status, expected", [
    ("10 and 20", "answered", "correct"), ("10 only", "answered", "partial"), ("It is 77", "answered", "wrong"),
    ("I could not find it", "partial", "could_not_answer"), ("", "failed", "error")])
def test_the_reference_decides(answer, status, expected):
    assert judge(CASE, Outcome(status=status, answer=answer), REF)[0] == expected


def test_a_broken_reference_is_not_the_assistants_fault():
    assert judge(CASE, Outcome(status="answered", answer="10"), Reference(error="boom")) == ("not_scored", "reference query: boom")
    assert judge(CASE, Outcome(status="answered", answer="10"), None)[0] == "not_scored"


def test_the_worse_of_two_checks_counts():
    case = Case(id="a", question="How many?", expect={"numbers": ["99"]})
    assert judge(case, Outcome(status="answered", answer="10 and 20"), REF)[0] == "wrong"


async def test_a_run_goes_on_after_an_error_and_counts_unstable_cases():
    answers = iter(["7", RuntimeError("down"), "8", "5"])

    async def ask(question):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return Outcome(status="answered", answer=a, llm_calls=2, input_tokens=100, output_tokens=20)

    cases = [Case(id="x", question="q", expect={"numbers": ["7"]}), Case(id="y", question="q", expect={"numbers": ["5"]})]
    run = await run_cases(ask, cases, labels=Labels(industry="demo"), repeat=2)
    s = run.summary
    assert [r.result for r in run.records] == ["correct", "error", "wrong", "correct"] and run.records[1].error_type == "RuntimeError"
    assert (s.correct, s.wrong, s.errors, s.correct_percent, s.unstable_cases) == (2, 1, 1, 50.0, 2)
    assert "50.0% correct (2 of 4 scored)" in to_markdown(run)


async def test_nothing_scored_is_not_zero_percent():
    async def ask(question):
        return Outcome(status="answered", answer="hello")

    run = await run_cases(ask, [CASE], labels=Labels())
    assert run.summary.correct_percent is None and "nothing could be scored" in to_markdown(run)


def test_cases_file(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("cases:\n  - {id: a, question: One, reference_sql: SELECT 1 FROM __CATALOG__.s.t}\n", encoding="utf-8")
    assert load_cases(path, "cat")[0].reference_sql == "SELECT 1 FROM cat.s.t"
    path.write_text("cases:\n  - {id: a, question: One}\n  - {id: a, question: Two}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        load_cases(path)
