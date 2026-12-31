r"""Turn reviewed user feedback into draft test cases, from the `backend` folder:

    .venv\Scripts\python -m finchat_agents.eval.promote

Reads (never writes) the feedback a reviewer set to `accepted` in finance_chat_message_feedback. A liked answer that used one query
becomes a case with that query as its reference; a disliked one becomes a case with the figures of the expected answer. Anything
else is listed as left out. The cases go to eval_reports/promoted_cases.yaml, which holds company data and stays out of Git.
Check each one, then move it to questions.yaml of the industry pack. A case that is already in the file is not changed."""
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from typing import Any

import yaml

from text2sql_kit.evaluation.runner import Case
from text2sql_kit.number_check import extract_numbers

from ..config import BASE_DIR, get_settings

OUT_FILE = BASE_DIR / "eval_reports" / "promoted_cases.yaml"
NOT_RUN = "-- NOT RUN"
HEADER = "# Drafts made from reviewed feedback by eval/promote.py. Company data: keep out of Git. Check each case before use.\n"


def feedback_query(catalog: str, schema: str) -> str:
    base = f"{catalog}.{schema}"
    return (f"SELECT f.feedback_id, f.rating, f.expected_answer, m.question_text, m.standalone_question, m.sql_text "
            f"FROM {base}.finance_chat_message_feedback f JOIN {base}.finance_chat_messages m ON m.message_id = f.message_id "
            f"WHERE f.is_current = true AND f.review_status = 'accepted' AND f.eval_case_id IS NULL ORDER BY f.created_at")


def _expected_numbers(expected: str, question: str) -> list[str]:
    """The figures of the expected answer, without those of the question and without years, days and months."""
    asked = {n.value for n in extract_numbers(question)}
    return [str(n.value) for n in extract_numbers(expected)
            if n.value not in asked and not (n.value == n.value.to_integral_value() and 1990 <= abs(n.value) <= 2100)]


def to_case(row: dict[str, Any]) -> tuple[Case | None, str]:
    """(case, why there is none)."""
    question = str(row.get("standalone_question") or row.get("question_text") or "").strip()
    if not question:
        return None, "no question"
    case_id = f"fb-{str(row['feedback_id'])[:8]}"
    if int(row.get("rating") or 0) > 0:
        queries = [q for q in str(row.get("sql_text") or "").split(";\n") if q.strip()]
        if len(queries) != 1 or queries[0].lstrip().startswith(NOT_RUN):
            return None, "the answer did not come from exactly one query: write the reference query by hand"
        return Case(id=case_id, question=question, reference_sql=queries[0].strip()), ""
    numbers = _expected_numbers(str(row.get("expected_answer") or ""), question)
    if not numbers:
        return None, "no figure in the expected answer: write the case by hand"
    return Case(id=case_id, question=question, expect={"kind": "answer", "numbers": numbers}), ""


def promote(rows: list[dict[str, Any]], out: Path) -> tuple[int, list[str]]:
    """Add the new cases to the file: (how many, what was left out and why)."""
    kept = (yaml.safe_load(out.read_text(encoding="utf-8")) or {}).get("cases", []) if out.is_file() else []
    ids, added, left_out = {c["id"] for c in kept}, [], []
    for row in rows:
        case, why = to_case(row)
        if case is None:
            left_out.append(f"{str(row.get('feedback_id'))[:8]}: {why}")
        elif case.id not in ids:
            ids.add(case.id)
            added.append(case.model_dump(exclude_defaults=True))
    if added:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(HEADER + yaml.safe_dump({"cases": [*kept, *added]}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return len(added), left_out


async def _read() -> list[dict[str, Any]]:
    from ..storage.aiops import build_store

    store = build_store(get_settings())
    if store is None:
        raise SystemExit("The app tables are not configured: set the Databricks settings first.")
    return await store.executor.query(feedback_query(store.catalog, store.schema), {})


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft test cases from accepted feedback")
    parser.add_argument("--out", type=Path, default=OUT_FILE)
    out = parser.parse_args().out
    added, left_out = promote(asyncio.run(_read()), out)
    print(f"{added} new case(s) in {out}")
    for line in left_out:
        print(f"left out {line}")


if __name__ == "__main__":
    main()
