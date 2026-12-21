"""Saves evaluation runs in the app's own tables (finance_chat_eval_*), where the dashboard reads them. Same rules as every other
write of the app: MERGE with typed parameters, only finance_chat_* tables in APP_CATALOG.APP_SCHEMA."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any, get_args

from pydantic import BaseModel

from text2sql_kit.evaluation.records import EvalDetail, EvalRecord, EvalRun, EvalSummary

from .aiops import COLUMNS, KEYS, NEVER_UPDATE, AiopsStore, ddl_statements

EVAL_DDL = Path(__file__).resolve().parent / "eval_ddl.sql"
RUNS, RECORDS, DETAILS = "finance_chat_eval_runs", "finance_chat_eval_records", "finance_chat_eval_details"
RENAMED = {"format": "format_version", "repeat": "repeat_no"}  # words with a meaning in SQL
BATCH = 50
_TYPES = {int: "INT", float: "DOUBLE", dt.datetime: "TIMESTAMP"}


def _columns(model: type[BaseModel]) -> dict[str, str]:
    out = {}
    for name, field in model.model_fields.items():
        kinds = [a for a in (get_args(field.annotation) or (field.annotation,)) if a in _TYPES]
        out[RENAMED.get(name, name)] = _TYPES[kinds[0]] if kinds else "STRING"
    return out


for _table, _model, _keys in ((RUNS, EvalSummary, ["run_id"]), (RECORDS, EvalRecord, ["run_id", "case_id", "repeat_no"]),
                              (DETAILS, EvalDetail, ["run_id", "case_id", "repeat_no"])):
    COLUMNS[_table], KEYS[_table], NEVER_UPDATE[_table] = _columns(_model), _keys, set()


def _row(item: BaseModel) -> dict[str, Any]:
    return {RENAMED.get(k, k): v for k, v in item.model_dump().items()}


async def save_run(store: AiopsStore, run: EvalRun, *, details: bool = False) -> None:
    """`details`: also save questions, answers and SQL. They are company data, so this is a decision, not a default."""
    for table, items in ((RECORDS, run.records), (DETAILS, run.details if details else [])):
        for i in range(0, len(items), BATCH):
            await store.upsert(table, [_row(x) for x in items[i:i + BATCH]])
    await store.upsert(RUNS, [_row(run.summary)])  # last: a run that is listed is complete


def eval_ddl() -> list[str]:
    return ddl_statements(file=EVAL_DDL)
