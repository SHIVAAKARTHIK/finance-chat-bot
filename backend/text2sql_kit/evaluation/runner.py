"""Ask every case, score it, and return records, details and a summary in the standard format (records.py).

    run = await run_cases(ask, load_cases(path), labels=labels, deps=deps, user=user, repeat=3)

`ask(question) -> Outcome` is the only thing a project writes: how its assistant is called. `ask_text2sql(bot)` does it for app.py.
"""
from __future__ import annotations

import csv
import datetime as dt
import statistics
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .records import EvalDetail, EvalRecord, EvalRun, EvalSummary, Labels, Result
from .reference import compare, run_reference
from .scoring import EvalCase, answer_numbers, score

ORDER: list[Result] = ["error", "wrong", "could_not_answer", "partial", "correct"]  # the worse one counts when a case has two checks


class Case(BaseModel):
    """A question with a known answer: `reference_sql` (run at the same moment), `expect` (numbers, texts, or that it must be refused:
    see scoring.py), or both. Without either it is asked but not scored."""

    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    reference_sql: str = ""
    expect: dict[str, Any] = Field(default_factory=dict)


class Outcome(BaseModel):
    """What an assistant gave back for one question."""

    status: str
    answer: str = ""
    tables: list[dict[str, Any]] = Field(default_factory=list)  # {"columns", "rows"}
    sql: list[str] = Field(default_factory=list)
    mode: str = ""
    unsupported_numbers: int = 0
    llm_calls: int = 0
    sql_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float | None = None  # None: measured by the runner


Ask = Callable[[str], Awaitable[Outcome]]


def load_cases(path: Path, catalog: str | None = None) -> list[Case]:
    from ..config import with_catalog

    data = yaml.safe_load(with_catalog(path.read_text(encoding="utf-8"), catalog)) or {}
    cases = [Case.model_validate(c) for c in data.get("cases", [])]
    if len({c.id for c in cases}) != len(cases):
        raise ValueError("case ids must be unique")
    return cases


def ask_text2sql(bot: Any, **kw: Any) -> Ask:
    async def ask(question: str) -> Outcome:
        a = await bot.ask(question, **kw)
        return Outcome(status=a.status, answer=a.answer, tables=a.tables, sql=a.sql, unsupported_numbers=len(a.unsupported_numbers),
                       llm_calls=a.llm_calls, sql_calls=len(a.sql), input_tokens=a.input_tokens, output_tokens=a.output_tokens)

    return ask


def judge(case: Case, out: Outcome, reference: Any) -> tuple[Result, str]:
    """(result, note). A reference query that did not run scores nothing: it says nothing about the assistant."""
    if out.status == "failed":
        return "error", "the assistant failed"
    found: list[tuple[Result, str]] = []
    check, note = compare(reference, answer_numbers(out.answer, out.tables))
    if check == "match":
        found.append(("correct", ""))
    elif check == "partial":
        found.append(("partial", f"{note} of the reference numbers"))
    elif check == "differs":
        gave_up = out.status in ("partial", "clarification", "declined")
        found.append(("could_not_answer" if gave_up else "wrong", f"{note} of the reference numbers"))
    if case.expect:
        s = score(EvalCase(id=case.id, question=case.question, expect=case.expect), out.status, out.answer, out.tables)
        found.append((s.category, s.note or ", ".join(s.missing_numbers + s.missing_text)))
    if not found:
        return "not_scored", f"reference query: {note}" if check == "reference_failed" else ""
    return min(found, key=lambda f: ORDER.index(f[0]))


async def run_cases(ask: Ask, cases: list[Case], *, labels: Labels, deps: Any = None, user: Any = None, repeat: int = 1,
                    on_result: Callable[[EvalRecord, EvalDetail], None] | None = None) -> EvalRun:
    """`deps`, `user`: needed for reference SQL (the kit's DataDeps, and whose access the query runs with)."""
    run_id, started = str(uuid.uuid4()), dt.datetime.now(dt.timezone.utc)
    records: list[EvalRecord] = []
    details: list[EvalDetail] = []
    for number in range(1, repeat + 1):
        for case in cases:
            reference = await run_reference(deps, user, case.reference_sql) if case.reference_sql.strip() and deps is not None else None
            at, t0, error = dt.datetime.now(dt.timezone.utc), time.perf_counter(), ""
            try:
                out = await ask(case.question)
            except Exception as exc:  # one broken question must not end the run
                out, error = Outcome(status="failed"), type(exc).__name__
            seconds = out.seconds if out.seconds is not None else time.perf_counter() - t0
            result, note = judge(case, out, reference)
            records.append(EvalRecord(
                **labels.model_dump(), run_id=run_id, case_id=case.id, repeat=number, executed_at=at, result=result, status=out.status,
                mode=out.mode, unsupported_numbers=out.unsupported_numbers, seconds=round(seconds, 2), llm_calls=out.llm_calls,
                sql_calls=out.sql_calls, input_tokens=out.input_tokens, output_tokens=out.output_tokens, error_type=error))
            details.append(EvalDetail(run_id=run_id, case_id=case.id, repeat=number, question=case.question, answer=out.answer,
                                      sql_text="\n;\n".join(out.sql), note=note))
            if on_result:
                on_result(records[-1], details[-1])
    return EvalRun(summary=summarize(records, labels, run_id, started), records=records, details=details)


def summarize(records: list[EvalRecord], labels: Labels, run_id: str, started: dt.datetime) -> EvalSummary:
    count = {r: sum(x.result == r for x in records) for r in ORDER}
    scored = sum(count.values())
    mean = lambda values: round(statistics.mean(values), 1) if values else 0.0  # noqa: E731
    by_case: dict[str, set[str]] = {}
    for r in records:
        by_case.setdefault(r.case_id, set()).add(r.result)
    return EvalSummary(
        **labels.model_dump(), run_id=run_id, executed_at=started, questions=len(records), scored=scored, correct=count["correct"],
        partial=count["partial"], could_not_answer=count["could_not_answer"], wrong=count["wrong"], errors=count["error"],
        correct_percent=round(100 * count["correct"] / scored, 1) if scored else None,
        typical_seconds=round(statistics.median([r.seconds for r in records]), 1) if records else 0.0,
        slowest_seconds=max((r.seconds for r in records), default=0.0), average_llm_calls=mean([r.llm_calls for r in records]),
        average_tokens=mean([r.input_tokens + r.output_tokens for r in records]),
        answers_with_unsupported_numbers=sum(r.unsupported_numbers > 0 for r in records),
        unstable_cases=sum(len(v) > 1 for v in by_case.values()))


def to_markdown(run: EvalRun) -> str:
    s = run.summary
    shown = "nothing could be scored" if s.correct_percent is None else f"{s.correct_percent}% correct ({s.correct} of {s.scored} scored)"
    lines = [f"# Evaluation {s.executed_at:%Y-%m-%d %H:%M} UTC", "", f"**{shown}** | partial {s.partial} | could not answer "
             f"{s.could_not_answer} | **wrong {s.wrong}** | errors {s.errors}", "",
             ", ".join(f"{k}: {v}" for k, v in s.model_dump(include=set(Labels.model_fields)).items() if v), "",
             f"Typical {s.typical_seconds} s, slowest {s.slowest_seconds} s, {s.average_llm_calls} model calls and {s.average_tokens} tokens per "
             f"question. Cases whose repeats disagree: {s.unstable_cases}.", "",
             "| Case | Repeat | Result | Status | Seconds | Note |", "|---|---|---|---|---|---|"]
    for r, d in zip(run.records, run.details):
        note = " ".join(d.note.split()).replace("|", "/")[:120]
        lines.append(f"| {r.case_id} | {r.repeat} | {r.result} | {r.status} | {r.seconds} | {note} |")
    return "\n".join(lines) + "\n"


def write_reports(run: EvalRun, folder: Path) -> list[Path]:
    """scores_*.csv and evaluation_*.md hold no content; details_*.csv holds questions, answers and SQL (company data)."""
    folder.mkdir(parents=True, exist_ok=True)
    stamp = f"{run.summary.executed_at:%Y%m%d_%H%M%S}"
    out = []
    for name, rows, model in (("scores", run.records, EvalRecord), ("details", run.details, EvalDetail)):
        path = folder / f"{name}_{stamp}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(model.model_fields))
            writer.writeheader()
            for r in rows:  # text starting like a formula must stay text when the file is opened in Excel
                writer.writerow({k: f"'{v}" if isinstance(v, str) and v[:1] in tuple("=+-@") else v for k, v in r.model_dump().items()})
        out.append(path)
    report = folder / f"evaluation_{stamp}.md"
    report.write_text(to_markdown(run), encoding="utf-8")
    return [report, *out]
