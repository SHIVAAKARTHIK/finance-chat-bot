"""Rules per business area reach the agents, definitions match the way people ask, and two generic SQL checks."""
from __future__ import annotations

import pytest

from text2sql_kit.access.rbac import UserAccess
from finchat_agents.agents.fast_path import _context
from finchat_agents.agents.specialists import KnowledgeAgent, SqlAgent
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.knowledge.models import GlossaryEntry
from text2sql_kit.tools.sql_guard import GuardError, check_tables, guard_sql, parse_single_select

from .fakes import make_deps
from .test_agents import ALL

C = "lakehouse_mvpai.silver."


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def entry(term, *aliases, tables=()):
    return GlossaryEntry(term=term, aliases=list(aliases), tables=list(tables), text=term)


def terms(kb, text, glossary, domains=None):
    saved, kb.glossary = kb.glossary, glossary
    try:
        return [g.term for g in kb.glossary_lookup(text, domains)]
    finally:
        kb.glossary = saved


def test_plural_and_split_words_still_match_a_definition(kb):
    gloss = [entry("pending closure", "open reconciliation"), entry("book value")]
    assert terms(kb, "How many reconciliations are open?", gloss) == ["pending closure"]
    assert terms(kb, "total book values by category", gloss) == ["book value"]
    assert terms(kb, "open the report about the bank reconciliation and much more besides", gloss) == []


def test_a_longer_definition_wins_over_a_shorter_one_on_the_same_words(kb):
    gloss = [entry("net amount", "net"), entry("net book value")]
    assert terms(kb, "what is the net book value", gloss) == ["net book value"]


def test_definitions_of_other_business_areas_are_left_out(kb):
    gloss = [entry("net amount", "net", tables=["silver.fact_fynapse_slr_journals"]), entry("anything", "income")]
    assert terms(kb, "net income", gloss, domains=["gl"]) == ["anything"]


def test_a_specific_definition_brings_its_table_and_area_first(kb):
    question = "How many reconciliations are open for a company this month?"
    assert kb.candidate_tables(question, ["*"])[0] == "silver.adra_account_facts"
    assert kb.domains_for(question, ["*"])[0] == "recon"
    assert "silver.adra_account_facts" not in kb.candidate_tables(question, ["fa"])


def test_domain_notes_must_name_a_real_domain(kb):
    saved, kb.domain_notes = kb.domain_notes, {"nonsense": "x"}
    try:
        assert any("domains/nonsense.md" in e for e in kb.validate()[0])
    finally:
        kb.domain_notes = saved


async def test_agents_get_the_rules_of_the_areas_in_the_task_only_for_allowed_areas(kb):
    saved, kb.domain_notes = kb.domain_notes, {"recon": "RECON-RULE", "fa": "FA-RULE"}
    try:
        agent = SqlAgent.__new__(SqlAgent)
        agent.kb = kb
        text = await KnowledgeAgent.extra_context(agent, "How many account reconciliations are not finalized?",
                                                  type("Ctx", (), {"user": ALL, "extras": {}})())
        assert "RECON-RULE" in text and "FA-RULE" not in text
        fa_only = kb.notes_for(kb.domains_for("How many account reconciliations are not finalized?", ["fa"]))
        assert "RECON-RULE" not in fa_only
    finally:
        kb.domain_notes = saved


def test_the_fast_path_prompt_carries_the_area_rules(kb):
    deps, _ = make_deps(kb=kb)
    saved, kb.domain_notes = kb.domain_notes, {"recon": "RECON-RULE"}
    try:
        assert "RECON-RULE" in _context(deps, ALL, "reconciliations", ["silver.adra_account_facts"], [])
    finally:
        kb.domain_notes = saved


COUNT = f"SELECT COUNT(*) FROM {C}adra_account_facts f "
ON = "ON f.LEGAL_ENTITY_KEY = le.LEGAL_ENTITY_KEY AND f.ENGAGEMENT_KEY = le.ENGAGEMENT_KEY"


@pytest.mark.parametrize("sql", [
    COUNT + f"JOIN {C}adra_legal_entity_dimensions le " + ON,
    COUNT + f"INNER JOIN {C}adra_legal_entity_dimensions le " + ON + " WHERE f.ACCOUNT_STATUS = 'Approved'",
    f"SELECT COUNT(*) FROM {C}adra_legal_entity_dimensions le LEFT JOIN {C}adra_account_facts f " + ON,
])
def test_a_join_that_only_drops_rows_is_refused(kb, sql):
    with pytest.raises(GuardError, match="Remove the join"):
        guard_sql(sql, kb, ALL, 100)


def test_a_join_used_to_filter_or_label_is_allowed_and_noted(kb):
    filtered = guard_sql(COUNT + f"JOIN {C}adra_legal_entity_dimensions le " + ON + " WHERE le.ENTITY_CODE = '100'",
                         kb, ALL, 100)
    assert any("no matching row" in n for n in filtered.notes)
    grouped = guard_sql(f"SELECT le.ENTITY_NAME, COUNT(*) FROM {C}adra_account_facts f LEFT JOIN "
                        f"{C}adra_legal_entity_dimensions le " + ON + " GROUP BY le.ENTITY_NAME", kb, ALL, 100)
    assert grouped.notes == []
    assert guard_sql(COUNT + f"LEFT JOIN {C}adra_legal_entity_dimensions le " + ON, kb, ALL, 100).notes == []


def test_summing_a_repeated_column_is_refused(kb):
    t = "lakehouse_mvpai.gold.capitalization_workbench"
    for sql in (f"SELECT SUM(AMOUNT) FROM {t}", f"WITH x AS (SELECT AMOUNT FROM {t}) SELECT AVG(x.AMOUNT) FROM x"):
        with pytest.raises(GuardError, match="Do not sum or average"):
            guard_sql(sql, kb, ALL, 100)
    guard_sql(f"SELECT LEGAL_ENTITY, COUNT(DISTINCT ASSET_ID) FROM {t} GROUP BY LEGAL_ENTITY", kb, ALL, 100)


@pytest.mark.parametrize("view", ["depreciation_workbench", "disposal_workbench", "fa_disposal_trends"])
def test_views_that_mix_companies_are_refused_and_point_to_the_journal(kb, view):
    with pytest.raises(GuardError, match="not reliable.*Query lakehouse_mvpai.silver.fact_asset_journal"):
        guard_sql(f"SELECT COUNT(*) FROM lakehouse_mvpai.gold.{view}", kb, ALL, 100)
    assert f"gold.{view}" not in kb.searchable()


@pytest.mark.parametrize("table, bad, good", [
    ("gold.vw_balance_sheet", "SELECT SUM(BS_AMOUNT) FROM {t}", "SELECT SUM(BS_AMOUNT) FROM {t} WHERE RE_BUCKET <> 'PY'"),
    ("gold.mc_kpi", "SELECT SUM(AMOUNT) FROM {t}", "SELECT KPI, SUM(AMOUNT) FROM {t} GROUP BY KPI"),
    ("gold.manage_bus_kpi", "SELECT KPI, SUM(TRY_CAST(MTD_AMOUNT AS DECIMAL(38,2))) FROM {t} GROUP BY KPI",
     "SELECT KPI, SUM(TRY_CAST(MTD_AMOUNT AS DECIMAL(38,2))) FROM {t} WHERE POSTING_SCHEMA = 'US_GAAP' GROUP BY KPI"),
])
def test_a_total_that_would_mix_or_repeat_amounts_is_refused(kb, table, bad, good):
    t = "lakehouse_mvpai." + table
    with pytest.raises(GuardError, match="must filter or group by"):
        guard_sql(bad.format(t=t), kb, ALL, 100)
    guard_sql(good.format(t=t), kb, ALL, 100)
    guard_sql(f"SELECT * FROM {t}", kb, ALL, 100)  # reading rows is not a total


def test_bank_identifiers_are_personal_data(kb):
    page = kb.tables["silver.dim_bank_account_table_bi_entities"]
    assert all(page.column(c).pii for c in ("IBAN", "SWIFT_NO", "BANK_SORT_CODE", "QRIBAN_CH"))


def test_an_unreliable_table_is_refused_with_the_reason(kb):
    with pytest.raises(GuardError, match="not reliable"):
        check_tables(parse_single_select("SELECT * FROM lakehouse_mvpai.gold.fa_disposal_trends"), kb)


def test_every_example_query_passes_the_checks(kb):
    everyone = ALL
    for e in kb.examples:
        guard_sql(e.sql, kb, everyone, 1000)


def test_domain_notes_stay_short_and_hold_no_data_snapshot(kb):
    assert kb.domain_notes
    for domain, text in kb.domain_notes.items():
        assert len(text) < 4000, domain
        assert not __import__("re").search(r"\d{1,3}(,\d{3})+|\$\d|\d+ rows|20\d\d-\d\d-\d\d", text), domain
