"""The Databricks catalog comes from DATABRICKS_CATALOG: knowledge, prompts, summary queries and filters follow it."""
from __future__ import annotations

import pytest

from finchat_agents.config import CATALOG_TOKEN, with_catalog
from finchat_agents.knowledge.loader import Knowledge

NEW = "lakehouse_other_env"


def test_with_catalog_fills_in_the_token():
    assert with_catalog(f"FROM {CATALOG_TOKEN}.gold.t", NEW) == f"FROM {NEW}.gold.t"
    assert with_catalog("FROM somewhere_else.gold.t", NEW) == "FROM somewhere_else.gold.t"


def test_knowledge_follows_the_configured_catalog_everywhere():
    kb = Knowledge.load(catalog=NEW)
    assert all(p.meta.catalog == NEW for p in kb.tables.values())
    assert all(p.meta.fqn.startswith(NEW + ".") for p in kb.tables.values())
    blob = "\n".join([kb.rules, *(p.body for p in kb.tables.values()), *(e.sql for e in kb.examples if getattr(e, "sql", None))])
    assert CATALOG_TOKEN not in blob
    # no catalog given: the configured one (DATABRICKS_CATALOG); the token never reaches the agents
    assert all(CATALOG_TOKEN not in p.meta.fqn for p in Knowledge.load().tables.values())


def test_prompts_and_summary_queries_follow_the_configured_catalog(monkeypatch):
    from finchat_agents import config
    from finchat_agents.agents.specialists import load_prompt
    from finchat_agents.summary.facts import load_config

    monkeypatch.setattr(config.get_settings(), "databricks_catalog", NEW)
    load_prompt.cache_clear()
    try:
        assert CATALOG_TOKEN not in load_prompt("fast_sql") and NEW in load_prompt("fast_sql")
    finally:
        load_prompt.cache_clear()
    cfg = load_config(config.get_settings().resolve_path("config/summary_metrics.yaml"), NEW)
    assert CATALOG_TOKEN not in "".join(m.sql for m in cfg.metrics) and NEW in "".join(m.sql for m in cfg.metrics)


def test_a_query_on_the_configured_catalog_passes_the_guard_and_the_old_name_does_not():
    import pytest

    from finchat_agents.tools.sql_guard import GuardError, guard_sql

    from .test_data_tools import ALL

    kb = Knowledge.load(catalog=NEW)
    page = kb.tables["silver.adra_account_facts"]
    col = next(c.name for c in page.columns if c.type.upper().startswith("STRING"))
    guard_sql(f"SELECT {col} FROM {page.meta.fqn}", kb, ALL, 100)
    with pytest.raises(GuardError):
        guard_sql(f"SELECT {col} FROM {page.meta.fqn.replace(NEW, "lakehouse_old_name")}", kb, ALL, 100)


def test_examples_can_be_switched_off():
    from finchat_agents.config import Settings

    assert Settings(_env_file=None).sql_examples_enabled is False  # off by default: examples hold one client's values
    off = Knowledge.load(examples=False)
    assert off.examples == [] and off.similar_examples("reconciliation status of an account") == []
    assert Knowledge.load().examples  # still loadable when switched on


def test_search_ranks_gold_before_a_similar_silver_table_of_the_same_area():
    from finchat_agents.knowledge.loader import GOLD_BOOST

    kb = Knowledge.load()
    q = "fynapse journal lines"
    raw = dict(kb.index.search(q, k=40, allowed=kb.searchable(None)))
    hits = kb.search_tables(q, k=10)
    for gold in (h for h in hits if h.layer == "gold"):
        for silver in (h for h in hits if h.layer == "silver" and h.domain == gold.domain):
            if raw[silver.table] <= raw[gold.table] * GOLD_BOOST:
                assert hits.index(gold) < hits.index(silver), (gold.table, silver.table)
    assert hits[0].layer == "gold"


def test_gold_switched_off_leaves_only_silver():
    from finchat_agents.config import Settings
    from finchat_agents.tools.sql_guard import GuardError, guard_sql

    from .test_data_tools import ALL

    assert Settings(_env_file=None).gold_required is True
    kb = Knowledge.load(gold=False)
    assert all(not t.startswith("gold.") for t in kb.searchable(None))
    for q in ("outstanding supplier invoices", "total revenue by company", "fynapse journal lines"):
        assert all(h.layer != "gold" for h in kb.search_tables(q, k=10))
        tables = kb.candidate_tables(q, ["*"], k=5)
        assert all(not t.startswith("gold.") for t in tables), tables
        text = kb.concept_context(kb.concepts_for(q, ["*"], tables))  # a gold concept is told to use silver
        assert ".gold." not in text
    assert "Silver tables only" in kb.rules
    assert all(p.meta.status == Knowledge.load().tables[t].meta.status for t, p in kb.tables.items())  # never marked broken
    with pytest.raises(GuardError, match="gold tables are switched off here"):
        guard_sql("SELECT INVOICE FROM lakehouse_mvpai.gold.fact_ap_invoices", kb, ALL, 10)


@pytest.mark.parametrize("gold", [True, False])
def test_open_supplier_invoices_have_a_source_with_and_without_gold(gold):
    kb = Knowledge.load(gold=gold)
    q = "How many supplier invoices are still open?"
    tables = kb.candidate_tables(q, ["*"], k=5)
    concepts = [c.id for c, _ in kb.concepts_for(q, ["*"], tables)]
    assert "silver.fact_kpmg_vend_payment_bi_vend_trans_open" in tables and "open_supplier_item" in concepts
    if gold:  # gold first, with the silver source next to it for the cross-check
        assert tables[0] == "gold.fact_ap_invoices" and concepts[0] == "supplier_invoice"
    else:
        assert all(not t.startswith("gold.") for t in tables) and "never answer that data is not available" in kb.rules.lower()


@pytest.mark.parametrize("question", [
    "Show overdue receivables by company", "What is the cash balance by bank account?",
    "What is total revenue in the income statement?", "Show the fixed asset register", "Show monthly depreciation",
    "Show subledger to ledger matching", "How many supplier invoices are still open?",
])
def test_with_gold_off_every_area_is_built_from_its_silver_sources(question):
    kb = Knowledge.load(gold=False)
    tables = kb.candidate_tables(question, ["*"], k=5)
    assert tables and all(t.startswith("silver.") for t in tables), tables
    text = kb.concept_context(kb.concepts_for(question, ["*"], tables))
    assert text and ".gold." not in text.replace("gold view", "")  # never told to query a gold table


def test_a_gold_concept_with_gold_off_names_the_silver_tables_it_is_built_from():
    kb = Knowledge.load(gold=False)
    concept = next(c for c in kb.concepts if c.id == "income_statement")
    assert kb.silver_sources(concept.table) and all(t.startswith("silver.") for t in kb.silver_sources(concept.table))
    from finchat_agents.knowledge import concept_map

    text = concept_map.render(concept, kb)
    assert "switched off" in text and "silver.fact_kpmg_general_journal_account_entries" in text


@pytest.mark.parametrize("question, table", [
    ("What is total revenue?", "silver.fact_kpmg_general_journal_account_entries"),
    ("Show the subsidiary ledger totals", "silver.fact_trail_balance_extractions"),
])
def test_gl_summary_views_have_silver_sources_when_gold_is_off(question, table):
    kb = Knowledge.load(gold=False)
    assert table in kb.candidate_tables(question, ["*"], k=3)


@pytest.mark.parametrize("gold", [True, False])
@pytest.mark.parametrize("question", [
    "How many managers still need to certify their team's access this month?",
    "Which access reviews are overdue?",
    "How many people does each manager review, and in which department?",
])
def test_access_review_questions_find_their_data(question, gold):
    kb = Knowledge.load(gold=gold)
    tables = kb.candidate_tables(question, ["*"], k=5)
    expected = "gold.vw_access_review" if gold else "silver.access_screen_rel_manager_reportee"
    assert expected in tables, tables
    assert "access_review" in [c.id for c, _ in kb.concepts_for(question, ["*"], tables)]


def test_a_question_about_the_role_based_access_log_control_is_not_blocked():
    from finchat_agents.guardrails.input_checks.self_inquiry import detect

    assert detect("Who owns the role based access log control?") == ("", "")


@pytest.mark.parametrize("gold", [True, False])
@pytest.mark.parametrize("question, view", [
    ("What is the latest SOC report and when was it issued?", "vw_audit_soc_report"),
    ("Were any control exceptions noted in the SOC report?", "vw_audit_soc_report"),
    ("Is a bridge letter available, and how do I request one?", "vw_audit_soc_report"),
    ("Where can I download the SOC 1 report?", "vw_audit_soc_report"),
    ("Which audit data extracts can I pull, and from which system?", "vw_audit_extraction_toolkit"),
])
def test_audit_questions_find_their_data_and_are_not_blocked(question, view, gold):
    from finchat_agents.guardrails.input_checks.self_inquiry import detect

    assert detect(question) == ("", ""), question
    kb = Knowledge.load(gold=gold)
    tables = kb.candidate_tables(question, ["*"], k=5)
    wanted = f"gold.{view}" if gold else f"silver.{view.removeprefix('vw_')}"
    assert any(t.startswith(wanted) for t in tables), tables
