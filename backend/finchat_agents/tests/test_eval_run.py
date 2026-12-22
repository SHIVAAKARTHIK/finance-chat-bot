"""The chatbot's evaluation run: the kit's runner on the orchestrator, with labels, saved in the app's own tables."""
from __future__ import annotations

import re

import pytest

from finchat_agents.config import Settings
from finchat_agents.eval.run import ask_chatbot, labels_of, pack_cases
from finchat_agents.storage import eval_store
from finchat_agents.storage.aiops import COLUMNS, KEYS, AiopsStore
from text2sql_kit.evaluation.runner import Case, run_cases
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake

from .test_agents import ALL, COUNT_SQL, make_orch, route, writer
from .test_storage_api import FakeExecutor


@pytest.fixture(scope="module")
def kb():
    return Knowledge.load()


async def _run(kb):
    script = [fake.tool_calls([route("simple_data", "How many reconciliations?")]),
              fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."})]
    orch, *_ = make_orch(kb, script, [writer("The count is 97.")])
    s = Settings(_env_file=None, app_env="qa", client_code="c01", deep_analysis=True)
    return await run_cases(ask_chatbot(orch, ALL), [Case(id="q1", question="How many reconciliations?", reference_sql=COUNT_SQL)],
                           labels=labels_of(s), deps=orch.deps, user=ALL)


async def test_the_chatbot_is_scored_with_its_labels(kb):
    run = await _run(kb)
    r, s = run.records[0], run.summary
    assert (r.result, r.mode, r.sql_calls) == ("correct", "fast", 1) and s.correct_percent == 100.0
    assert (s.industry, s.client, s.environment, s.engine) == ("insurance", "c01", "qa", "own+deep")
    assert re.fullmatch(r"\d+\.\d+\.\d+\+knowledge\.\d+\.\d+\.\d+", s.pack_version) and not s.pack_version.startswith("0.0.0") and s.kit_version and "claude" in s.model


@pytest.mark.parametrize("details", [False, True])
async def test_a_run_is_saved_without_content_unless_asked(kb, details):
    ex = FakeExecutor()
    run = await _run(kb)
    await eval_store.save_run(AiopsStore(ex), run, details=details)
    written = [re.search(r"MERGE INTO (\S+)", sql).group(1).split(".")[-1] for sql, _ in ex.statements]
    assert written == [eval_store.RECORDS, *([eval_store.DETAILS] if details else []), eval_store.RUNS]  # the run last
    assert all(".aiops.finance_chat_eval_" in sql for sql, _ in ex.statements)
    assert ("How many reconciliations?" in str(ex.statements)) is details


def test_the_ddl_matches_the_format():
    ddl = eval_store.eval_ddl()
    assert len(ddl) == 3
    for table in (eval_store.RUNS, eval_store.RECORDS, eval_store.DETAILS):
        stmt = next(s for s in ddl if f".{table} (" in s)
        columns = dict(re.findall(r"^  (\w+)\s+(STRING|INT|DOUBLE|TIMESTAMP)", stmt, re.M))
        assert columns == COLUMNS[table] and all(f"{k}" in stmt.split("PRIMARY KEY")[1] for k in KEYS[table])


def test_the_example_questions_and_older_files_load(tmp_path):
    pack = Settings(_env_file=None).pack_path
    assert len(pack_cases(pack / "questions.example.yaml")) == 2
    old = tmp_path / "q.yaml"
    old.write_text("cases:\n  - {id: a, question: One, genie_answer: '97'}\n", encoding="utf-8")
    assert pack_cases(old)[0].id == "a"
    with pytest.raises(SystemExit, match="no questions"):
        pack_cases(tmp_path / "none.yaml")
