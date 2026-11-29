"""The comparison runner: reference queries run live beside each answer; repeated runs are checked for agreement."""
from __future__ import annotations

from decimal import Decimal

import pytest

from finchat_agents.eval.compare import Case, load_cases, result_numbers, run_once, run_reference, summarize, write_reports
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.llm import fake

from .fakes import FakeMcpServer, data_responder, make_deps
from .test_agents import ALL, COUNT_SQL, make_orch, route, writer


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def test_only_measures_are_compared_not_keys_or_periods():
    columns = ["LEGAL_ENTITY_KEY", "FISCAL_YEAR", "company_code", "account_count", "total_balance"]
    types = ["string", "int", "string", "bigint", "decimal(18,2)"]
    assert result_numbers(columns, types, [["14781", 2026, "100", 7, "12.50"]]) == [Decimal("7"), Decimal("12.50")]


@pytest.mark.parametrize("sql", ["DELETE FROM lakehouse_mvpai.silver.adra_account_facts",
                                 "SELECT * FROM lakehouse_mvpai.aiops.finance_chat_messages"])
async def test_a_reference_query_stays_read_only_and_inside_the_catalog(kb, sql):
    deps, server = make_deps(kb=kb)
    ref = await run_reference(deps, ALL, sql)
    assert ref.error and not server.queries


async def test_a_question_is_compared_with_the_reference_run_at_the_same_time(kb, tmp_path):
    server = FakeMcpServer(data_responder)
    script = [fake.tool_calls([route("simple_data", "How many reconciliations?")]),
              fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."})]
    orch, _, _, server, _ = make_orch(kb, script * 1, [writer("The count is 97.")], server=server)
    case = Case(id="q1", question="How many reconciliations?", reference_sql=COUNT_SQL, genie_answer="There are 97.")
    first = await run_once(orch, ALL, case, 1)
    assert (first.reference_check, first.reference_found, first.genie_found) == ("match", "1/1", "1/1"), first
    assert first.databricks_queries >= 1 and first.message_id and first.sql

    second = first.model_copy(update={"run": 2, "result_numbers": "96", "reference_check": "differs"})
    row, = summarize([first, second])
    assert row["same_numbers"] is False and row["reference"] == "differs, match"

    table, summary = write_reports([first, second], tmp_path, "t")
    assert "q1" in summary.read_text(encoding="utf-8") and table.read_text(encoding="utf-8-sig").count("\n") >= 3


def test_cases_file(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("cases:\n  - id: a\n    question: One\n  - id: a\n    question: Two\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        load_cases(path)
