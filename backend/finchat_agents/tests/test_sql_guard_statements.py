"""SHOW, DESCRIBE and other non-query statements are refused by their first word, with a helpful message and without the
parser warning "unsupported syntax ... parsing as a 'Command'"."""
from __future__ import annotations

import logging

import pytest

from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.tools.sql_guard import GuardError

from .test_data_tools import FACTS, guard


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


@pytest.mark.parametrize("sql, word", [
    ("SHOW TABLES IN lakehouse_ins_dev.gold", "SHOW"),
    ("show tables in lakehouse_mvpai.silver", "SHOW"),
    ("  \n-- list them\nSHOW SCHEMAS IN lakehouse_mvpai", "SHOW"),
    ("/* x */ DESCRIBE TABLE lakehouse_mvpai.silver.adra_account_facts", "DESCRIBE"),
    ("DESC lakehouse_mvpai.silver.adra_account_facts", "DESC"),
    ("USE CATALOG lakehouse_mvpai", "USE"),
    ("EXPLAIN SELECT 1", "EXPLAIN"),
    ("OPTIMIZE lakehouse_mvpai.silver.adra_account_facts", "OPTIMIZE"),
    ("(SHOW TABLES IN lakehouse_mvpai.gold)", "SHOW"),
])
def test_non_query_statements_are_refused_by_their_first_word(kb, sql, word):
    with pytest.raises(GuardError) as ei:
        guard(kb, sql)
    assert f"{word} is not permitted" in str(ei.value)


def test_show_and_describe_point_to_the_catalog_tools(kb):
    for sql in ("SHOW TABLES IN lakehouse_mvpai.gold", "DESCRIBE lakehouse_mvpai.gold.t"):
        with pytest.raises(GuardError, match="search_tables and describe_table"):
            guard(kb, sql)
    with pytest.raises(GuardError) as ei:
        guard(kb, "DROP TABLE x")
    assert "search_tables" not in str(ei.value)


def test_no_parser_warning_is_logged_for_show(kb, caplog):
    with caplog.at_level(logging.DEBUG, logger="sqlglot"):
        with pytest.raises(GuardError):
            guard(kb, "SHOW TABLES IN lakehouse_ins_dev.gold")
    assert [r for r in caplog.records if r.name.startswith("sqlglot")] == []


def test_the_parser_command_warning_is_dropped_but_other_warnings_are_not(caplog):
    log = logging.getLogger("sqlglot")
    with caplog.at_level(logging.DEBUG, logger="sqlglot"):
        log.warning("'SHOW TABLES IN a.b' contains unsupported syntax. Falling back to parsing as a 'Command'.")
        log.warning("some other parser warning")
    assert [r.getMessage() for r in caplog.records if r.name == "sqlglot"] == ["some other parser warning"]


def test_normal_queries_are_unaffected(kb):
    ok = guard(kb, f"-- count\nSELECT COUNT(*) FROM {FACTS}")
    assert ok.tables and ok.limit_added
    assert guard(kb, f"  (SELECT COUNT(*) FROM {FACTS})").tables
    assert guard(kb, f"WITH c AS (SELECT ACCOUNT_KEY FROM {FACTS}) SELECT COUNT(*) FROM c").tables


def test_refused_queries_are_kept_in_the_audit_columns():
    import datetime as dt
    from finchat_agents.agents.orchestrator import AnswerEnvelope
    from finchat_agents.storage.records import final_message_row

    env = AnswerEnvelope(conversation_id="c", message_id="m", status="answered", answer="x")
    env.debug.sql_not_run = ["-- NOT RUN: Table t is broken\nSELECT 1 FROM t"]
    now = dt.datetime.now(dt.timezone.utc)
    row = final_message_row(env, user_id="u", turn_index=1, question="q", created_at=now, completed_at=now)
    assert "NOT RUN: Table t is broken" in row["sql_text"] and row["sql_source"] == "generated"
