"""The standard result format. Dashboards read it, so it only changes together with FORMAT."""
from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

FORMAT = 1
Result = Literal["correct", "partial", "could_not_answer", "wrong", "error", "not_scored"]


class Labels(BaseModel):
    """What produced a result. The same labels belong on telemetry, so scores and daily use can be compared."""

    industry: str = ""
    client: str = ""  # a code, never a client's name
    environment: str = ""
    engine: str = ""
    model: str = ""
    kit_version: str = ""
    pack_version: str = ""


class EvalRecord(Labels):
    """One question asked once. Numbers and labels only: no question, answer, SQL or user, so it can be shown to everyone who may
    open a dashboard."""

    format: int = FORMAT
    run_id: str
    case_id: str
    repeat: int = 1
    executed_at: dt.datetime
    result: Result
    status: str = ""  # what the assistant said: answered, partial, clarification, declined, failed
    mode: str = ""  # the route it took, when the project has several
    unsupported_numbers: int = 0  # numbers in the answer that are in no query result
    seconds: float = 0.0
    llm_calls: int = 0
    sql_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    error_type: str = ""


class EvalDetail(BaseModel):
    """The content behind a record. Holds company data: keep it apart, and show it only to people who may see that data."""

    run_id: str
    case_id: str
    repeat: int = 1
    question: str = ""
    answer: str = ""
    sql_text: str = ""
    note: str = ""  # what was missing or wrong


class EvalSummary(Labels):
    """One run in one row."""

    format: int = FORMAT
    run_id: str
    executed_at: dt.datetime
    questions: int = 0  # asked, repeats included
    scored: int = 0
    correct: int = 0
    partial: int = 0
    could_not_answer: int = 0
    wrong: int = 0
    errors: int = 0
    correct_percent: float | None = None  # of the scored ones; None when nothing could be scored
    typical_seconds: float = 0.0
    slowest_seconds: float = 0.0
    average_llm_calls: float = 0.0
    average_tokens: float = 0.0
    answers_with_unsupported_numbers: int = 0
    unstable_cases: int = 0  # cases whose repeats did not agree


class EvalRun(BaseModel):
    summary: EvalSummary
    records: list[EvalRecord] = Field(default_factory=list)
    details: list[EvalDetail] = Field(default_factory=list)
