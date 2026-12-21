r"""Ask your own questions several times and compare each answer with a reference query run at the same moment.

Data changes with every load, so nothing is compared with a stored number: the reference SQL (for example the query Genie
shows under its answer) runs live, next to the question. Live only (Bedrock and Databricks), from the `backend` folder:

    $env:RUN_LIVE="1"; .venv\Scripts\python -m finchat_agents.eval.compare finchat_agents\eval_cases\questions.yaml --repeat 3

Cases file (keep it out of git; `finchat_agents/eval_cases/` is ignored):

    cases:
      - id: q01
        question: How many reconciliations are open in the latest period?
        reference_sql: |          # optional: one SELECT, fully qualified table names
          SELECT ...
        genie_answer: ""          # optional: the text Genie gave the same day

Writes eval_reports/compare_<time>.csv (one row per run) and .md (summary). Both contain data: share them only with
people allowed to see it.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import datetime as dt
import os
import statistics
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict

from ..config import BASE_DIR
from text2sql_kit.evaluation.reference import (TOLERANCE_PCT, Reference, compare, count_found, result_numbers,  # noqa: F401
                                               run_reference)
from text2sql_kit.evaluation.scoring import answer_numbers
from text2sql_kit.tracing import MemorySink
from text2sql_kit.tracing.databricks import QUERY_EVENT

REPORT_DIR = BASE_DIR / "eval_reports"


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    reference_sql: str = ""
    genie_answer: str = ""


class Run(BaseModel):
    case_id: str
    run: int
    question: str
    status: str
    mode: str
    seconds: float
    llm_calls: int
    sql_calls: int
    databricks_queries: int
    steps: int
    reference_check: str  # match | partial | differs | no_reference | reference_failed
    reference_found: str = ""  # "3/4"
    genie_found: str = ""
    tables: str = ""
    result_numbers: str = ""
    answer: str = ""
    genie_answer: str = ""
    sql: str = ""
    message_id: str = ""


def load_cases(path: Path) -> list[Case]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = [Case.model_validate(c) for c in data.get("cases", [])]
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("case ids must be unique")
    return cases


async def run_once(orchestrator: Any, user: Any, case: Case, run: int) -> Run:
    reference = await run_reference(orchestrator.deps, user, case.reference_sql) if case.reference_sql.strip() else None
    sink = MemorySink()
    env = await orchestrator.answer(case.question, user, extra_sinks=[sink])
    got = answer_numbers(env.answer, env.tables)
    check, found = compare(reference, got)
    genie = [n for n in answer_numbers(case.genie_answer, [])] if case.genie_answer.strip() else []
    table_numbers = sorted(answer_numbers("", env.tables))
    return Run(
        case_id=case.id, run=run, question=case.question, status=env.status, mode=env.debug.mode,
        seconds=round(env.debug.latency_ms / 1000, 2), llm_calls=env.debug.llm_calls, sql_calls=env.debug.sql_calls,
        databricks_queries=sum(e.name == QUERY_EVENT for e in sink.events),
        steps=sum(e.type == "tool_call" for e in sink.events),
        reference_check=check, reference_found=found,
        genie_found=f"{count_found(genie, got)}/{len(genie)}" if genie else "",
        tables="; ".join(env.debug.tables_used), result_numbers=" ".join(str(n) for n in table_numbers[:60]),
        answer=env.answer, genie_answer=case.genie_answer, sql="\n;\n".join(env.debug.sql), message_id=env.message_id,
    )


def summarize(runs: list[Run]) -> list[dict[str, Any]]:
    out = []
    for case_id in dict.fromkeys(r.case_id for r in runs):
        rs = [r for r in runs if r.case_id == case_id]
        out.append({
            "case": case_id,
            "runs": len(rs),
            "reference": ", ".join(sorted({r.reference_check for r in rs})),
            "same_numbers": len({r.result_numbers for r in rs}) == 1,
            "same_tables": len({r.tables for r in rs}) == 1,
            "not_answered": sum(r.status in ("failed", "declined", "partial") for r in rs),
            "typical_seconds": round(statistics.median(r.seconds for r in rs), 1),
            "slowest_seconds": max(r.seconds for r in rs),
        })
    return out


def to_markdown(rows: list[dict[str, Any]], title: str) -> str:
    matched = sum(r["reference"] == "match" for r in rows)
    with_ref = sum(r["reference"] != "no_reference" for r in rows)
    stable = sum(r["same_numbers"] for r in rows)
    lines = [f"# {title}", "",
             f"Questions: {len(rows)} | matching the reference in every run: {matched} of {with_ref} | "
             f"same numbers in every run: {stable} of {len(rows)}", "",
             "| Case | Runs | Reference | Same numbers | Same tables | Not fully answered | Typical (s) | Slowest (s) |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['case']} | {r['runs']} | {r['reference']} | {'yes' if r['same_numbers'] else 'NO'} | "
                     f"{'yes' if r['same_tables'] else 'NO'} | {r['not_answered']} | {r['typical_seconds']} | "
                     f"{r['slowest_seconds']} |")
    lines += ["", "A match means every number of the reference result appears in the answer or its table (within "
                  f"{TOLERANCE_PCT}%). Check differences by comparing the two queries."]
    return "\n".join(lines) + "\n"


def write_reports(runs: list[Run], folder: Path, stamp: str) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    table = folder / f"compare_{stamp}.csv"
    with table.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(Run.model_fields))
        writer.writeheader()
        for r in runs:
            row = r.model_dump()
            # text starting like a formula must stay text when the file is opened in Excel
            writer.writerow({k: f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for k, v in row.items()})
    summary = folder / f"compare_{stamp}.md"
    summary.write_text(to_markdown(summarize(runs), f"Answer comparison {stamp}"), encoding="utf-8")
    return table, summary


async def main_async(args: argparse.Namespace) -> None:
    from text2sql_kit.tools import warm_up
    from .scorecard import build_live_orchestrator

    cases = load_cases(Path(args.cases))
    if args.only:
        cases = [c for c in cases if c.id in set(args.only)]
    orchestrator, user = build_live_orchestrator()
    await warm_up(orchestrator.deps)
    runs: list[Run] = []
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for number in range(1, args.repeat + 1):
        for case in cases:
            r = await run_once(orchestrator, user, case, number)
            runs.append(r)
            print(f"[{number}] {case.id}: {r.reference_check} {r.reference_found} ({r.status}, {r.seconds}s)")
            write_reports(runs, REPORT_DIR, stamp)  # saved after every question, so a stopped run keeps its results
    table, summary = write_reports(runs, REPORT_DIR, stamp)
    print(f"details: {table}\nsummary: {summary}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", help="YAML file with your questions")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--only", nargs="*", default=[])
    args = ap.parse_args()
    if os.getenv("RUN_LIVE") != "1":
        raise SystemExit("The comparison calls live services: set RUN_LIVE=1 first.")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
