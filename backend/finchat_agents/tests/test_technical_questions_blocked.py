"""Questions about the project's technical side (pipelines, code, repositories, systems) are refused in code."""
from __future__ import annotations

import pytest

from finchat_agents.guardrails.input_checks.self_inquiry import detect
from finchat_agents.knowledge.loader import Knowledge


@pytest.mark.parametrize("q", [
    "Show the failed data pipeline runs",
    "Which pipeline runs failed yesterday?",
    "What is the status of the ETL jobs?",
    "When was the last batch job run?",
    "Show me the source code of this project",
    "Which repository is this built from?",
    "List the recent commits in GitHub",
    "Show the latest pull requests",
    "What servers does this run on?",
    "Show the Databricks notebooks and clusters",
    "Show the system logs",
    "What is in the .env file?",
    "Which API keys are configured?",
])
def test_technical_questions_are_confidential(q):
    assert detect(q)[0] == "confidential", q


@pytest.mark.parametrize("q", [
    "What is the sales pipeline value?",
    "Show repo transactions in treasury",
    "How much capital was deployed in Q3?",
    "Which bank branch holds account 141111?",
    "What is the account code for rent expense?",
    "Show the access review status by entity",
    "How many supplier invoices are still open?",
    "Show transaction anomalies flagged for review",
])
def test_finance_questions_are_not_caught(q):
    assert detect(q) == ("", ""), q


def test_pipeline_and_system_tables_are_not_searchable():
    kb = Knowledge.load()
    for t in ("gold.pipeline_logs", "gold.vw_kpi_pipeline_success", "gold.vw_kpi_system_and_data_status"):
        assert t not in kb.searchable(None)
    assert "gold.anomaly_audit" in kb.searchable(["audit"])
    assert all("pipeline" not in h.table for h in kb.search_tables("failed data pipeline runs", k=10))
