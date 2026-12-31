"""The concepts layer: checked against the tables and joins, found from the user's words, and given to the agents."""
from __future__ import annotations

import re

import pytest

from finchat_agents.agents.fast_path import _context
from finchat_agents.agents.specialists import KnowledgeAgent, SqlAgent, format_examples
from text2sql_kit.knowledge import concept_map
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.tools.sql_guard import guard_sql

from .fakes import make_deps
from .test_agents import ALL


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def concept(kb, cid):
    return next(c for c in kb.concepts if c.id == cid)


def test_every_state_and_measure_runs_through_the_sql_checks(kb):
    assert {c.domain for c in kb.concepts} == {"recon", "fa", "ap", "ar", "cash", "subledger", "gl", "controls", "audit"}
    for c in kb.concepts:
        table = kb.tables[c.table].meta.fqn
        for s in c.states:
            guard_sql(f"SELECT COUNT(*) FROM {table} WHERE {s.condition}", kb, ALL, 10)
        for m in c.measures:
            guard_sql(f"SELECT {m.expression} AS value FROM {table}", kb, ALL, 10)


@pytest.mark.parametrize("change, message", [
    ({"table": "silver.no_such_table"}, "has no page"),
    ({"domain": "fa"}, "belongs to 'recon'"),
    ({"states": [concept_map.State(name="x", means="m", condition="NOT_A_COLUMN = 1")]}, "not plain columns"),
    ({"states": [concept_map.State(name="x", means="m", condition="COUNT(*) > 1")]}, "must not contain an aggregate"),
    ({"measures": [concept_map.Measure(name="x", means="m", expression="BALANCE")]}, "must be an aggregate"),
    ({"states": [concept_map.State(name="x", means="m", condition="ACCOUNT_STATUS IN (SELECT 1 FROM y)")]}, "sub-query"),
    ({"fields": [concept_map.FieldRef(name="x", means="m", columns=["MISSING"])]}, "no such columns"),
    ({"relations": [concept_map.Relation(to="nothing", means="m")]}, "does not exist"),
    ({"relations": [concept_map.Relation(to="recon_period", means="m", join="account_fact_to_account")]}, "does not connect"),
])
def test_a_concept_that_disagrees_with_the_data_model_is_rejected(kb, change, message):
    broken = concept(kb, "reconciliation").model_copy(update=change)
    others = [c for c in kb.concepts if c.id != "reconciliation"]
    assert any(message in e for e in concept_map.validate([broken, *others], kb)), concept_map.validate([broken, *others], kb)


def test_a_term_is_defined_in_one_place_only(kb):
    from text2sql_kit.knowledge.models import GlossaryEntry

    saved = kb.glossary
    kb.glossary = [*saved, GlossaryEntry(term="finalized", text="another meaning")]
    try:
        assert any("defined twice" in e for e in kb.validate()[0])
    finally:
        kb.glossary = saved


def test_the_users_words_find_the_concept_and_the_state(kb):
    question = "How many reconciliations are open in the latest period by company?"
    tables = kb.candidate_tables(question, ["*"])
    chosen = kb.concepts_for(question, ["*"], tables)
    assert chosen[0][0].id == "reconciliation" and "pending closure" in chosen[0][1]
    assert "recon_company" in [c.id for c, _ in chosen]

    question = "What is the book value of fixed assets by category?"
    chosen = kb.concepts_for(question, ["*"], kb.candidate_tables(question, ["*"]))
    assert chosen[0][0].id == "fixed_asset" and "NBV" in chosen[0][1]


def test_a_shared_word_does_not_pull_another_area_in(kb):
    question = "What is my count of fixed assets in legal entity 100"
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert tables[0] == "gold.fa_asset_register" and not any("adra_" in t for t in tables)
    assert {c.domain for c, _ in kb.concepts_for(question, ["*"], tables)} == {"fa"}


def test_concepts_stay_inside_the_users_role(kb):
    question = "How many reconciliations are open?"
    assert {c.domain for c, _ in kb.concepts_for(question, ["ap"], kb.candidate_tables(question, ["ap"]))} <= {"ap"}
    assert all(c.domain == "fa" for _, c, _ in kb.match_concepts("open assets and reconciliations", ["fa"]))


def test_the_concept_text_gives_tables_conditions_calculations_and_joins(kb):
    text = kb.concept_context([(concept(kb, "reconciliation"), {"pending closure"})])
    assert "lakehouse_mvpai.silver.adra_account_facts" in text
    assert "pending closure (asked about)" in text and "lower(trim(IS_FINALIZED)) = 'false'" in text
    assert "adra_account_facts.PERIOD_KEY = adra_period_dimensions.PERIOD_KEY" in text
    assert "only when a company is named" in text.lower()


async def test_agents_and_the_fast_path_receive_the_concepts(kb):
    agent = SqlAgent.__new__(SqlAgent)
    agent.kb = kb
    ctx = type("Ctx", (), {"user": ALL, "extras": {}})()
    text = await KnowledgeAgent.extra_context(agent, "Which reconciliations are outstanding?", ctx)
    assert "Business concepts of this task" in text and "lower(trim(ACCOUNT_STATUS)) <> 'approved'" in text

    deps, _ = make_deps(kb=kb)
    question = "Which reconciliations are outstanding?"
    prompt = _context(deps, ALL, question, kb.candidate_tables(question, ["*"], k=3), [])
    assert "## Business concepts" in prompt and prompt.count("Reconciliations whose status") == 0
    assert "## Glossary\n- outstanding" not in prompt  # not repeated outside the concept text


@pytest.mark.parametrize("question, concept_id", [
    ("How much is outstanding in accounts payable?", "supplier_invoice"),
    ("What is the value of open purchase orders?", "purchase_order"),
    ("What is the total of overdue receivables?", "overdue_receivable"),
    ("Show the cash reconciliation breaks", "cash_reconciliation"),
    ("How many Fynapse journals were posted?", "subledger_journal_line"),
    ("What is net income by fiscal year?", "income_statement"),
    ("What was the actual cash of each company at the end of last month?", "actual_cash"),
    ("Show total assets and total equity on the balance sheet", "balance_sheet"),
    ("How many account reconciliations are open?", "reconciliation"),
    ("What is the net book value of fixed assets?", "fixed_asset"),
])
def test_a_question_in_each_area_gets_its_concept_first(kb, question, concept_id):
    tables = kb.candidate_tables(question, ["*"], k=3)
    chosen = kb.concepts_for(question, ["*"], tables)
    assert chosen and chosen[0][0].id == concept_id, (tables, [c.id for c, _ in chosen])


def test_actual_cash_adds_entries_up_to_a_date_and_needs_ledger_access(kb):
    question = "Show actual cash by company as of a date"
    tables = kb.candidate_tables(question, ["*"], k=3)
    text = kb.concept_context(kb.concepts_for(question, ["*"], tables))
    assert "on or before it, never that date alone" in text and "MAIN_ACCOUNT LIKE '109%'" in text
    assert "actual_cash" not in [c.id for c, _ in kb.concepts_for(question, ["cash"], kb.candidate_tables(question, ["cash"]))]
    assert "on or before" in kb.notes_for(["cash"]) and "on or before" in kb.notes_for(["gl"])
    example = next(e for e in kb.examples if e.id == "actual_cash_by_company_as_of_date")
    assert "ACCOUNTING_DATE <= DATE" in example.sql and "ACCOUNTING_DATE = " not in example.sql


def test_a_book_value_question_without_a_company_is_not_shown_a_company_filter(kb):
    shown = kb.similar_examples("What is the total book value of fixed assets by asset class?", k=3, domains=["*"])
    assert shown[0].id == "fa_book_value_by_category"
    assert all("WHERE" not in e.sql or "LEGAL_ENTITY" not in e.sql.split("WHERE", 1)[1] for e in shown)
    text = format_examples(shown)
    assert "use none that this question does not ask for" in text and "'100'" not in text
    assert "name the companies they" in kb.notes_for(["fa"])


def test_fixed_asset_totals_without_a_company_use_the_books_matched_by_company_and_asset(kb):
    question = "What is the total book value of fixed assets by asset class?"
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert {"silver.dim_fixed_asset_books", "silver.fact_asset_master_transactions"} <= set(tables)
    for name in ("fa_book_value_by_category", "fa_asset_count_by_category", "fa_assets_by_status"):
        example = next(e for e in kb.examples if e.id == name)
        assert "gold." not in example.sql
    book_value = next(e for e in kb.examples if e.id == "fa_book_value_by_category")
    assert "t.ENTITY_ID = b.DATA_AREA_ID AND t.ASSET_ID = b.FIXED_ASSET_NUMBER" in book_value.sql
    assert "MAX(TRY_CAST(b.ACQUISITION_PRICE" in book_value.sql and "journal_currencies" in book_value.sql
    assert "register holds open assets of only some companies" in kb.notes_for(["fa"])


def test_disposals_and_depreciation_statuses_come_from_the_asset_journal(kb):
    assert concept(kb, "disposal").table == "silver.fact_asset_journal"
    question = "How many fixed assets were disposed each month?"
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert tables[0] == "silver.fact_asset_journal"
    assert kb.concepts_for(question, ["*"], tables)[0][0].id == "disposal"
    states = {s.name: s.condition for s in concept(kb, "asset_journal").states}
    assert states["approved asset journal lines not posted"] == "IS_POSTED = 'No' AND WORKFLOW_APPROVAL_STATUS = 'Approved'"
    for name in ("fa_disposals_by_month", "fa_depreciation_by_status"):
        sql = next(e for e in kb.examples if e.id == name).sql
        assert "DATA_AREA_ID AS company" in sql and "workbench" not in sql


def test_useful_life_and_remaining_life_are_separate(kb):
    fields = {f.name: f.columns for f in concept(kb, "fixed_asset").fields}
    assert fields["useful life"] == ["USEFUL_LIFE"] and fields["remaining life"] == ["REMAINING_LIFE"]


def test_carrying_value_and_replacement_risk_questions_stay_in_fixed_assets(kb):
    question = ("What is the balance sheet carrying value of fixed assets by category, and which categories carry "
                "replacement risk based on remaining useful life?")
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert tables[0] == "gold.fa_asset_register" and "gold.vw_balance_sheet" not in tables
    chosen = kb.concepts_for(question, ["*"], tables)
    assert {c.domain for c, _ in chosen} == {"fa"}
    notes = " ".join(kb.notes_for(["fa"]).split())
    assert "average remaining life is under 5 years" in notes and "not years" in notes


def test_remaining_life_is_documented_for_the_register_and_for_the_books(kb):
    books = {f.name: f.columns for f in concept(kb, "asset_book").fields}
    assert books["book service life"] == ["SERVICE_LIFE"]
    assert books["book periods remaining"] == ["DEPRECIATION_PERIODS_REMAINING", "DEPRECIATION_PERIODS"]
    sql = next(e for e in kb.examples if e.id == "fa_remaining_life_by_category").sql
    assert "NULLIF(TRY_CAST(b.DEPRECIATION_PERIODS AS DOUBLE), 0)" in sql and "SERVICE_LIFE" in sql
    assert "DATA_AREA_ID = '" not in sql and "journal_currencies" in sql  # no company typed in


def test_reconciliation_amounts_are_added_across_companies_only_in_the_common_currency(kb):
    measures = {m.name: m for m in concept(kb, "reconciliation").measures}
    for name, m in measures.items():
        if name == "number of reconciliations":
            continue
        if name.endswith("across companies"):
            assert "_ENGAGEMENT" in m.expression and m.within == "one period", name
        else:
            assert "_ENGAGEMENT" not in m.expression and m.within == "one period and one company", name
    items = {m.name: m.within for m in concept(kb, "reconciling_item").measures if m.within}
    assert items == {"reconciling item amount": "one period and one company",
                     "original currency amount": "one period and one currency"}
    notes = " ".join(kb.notes_for(["recon"]).split())
    assert "Never add AMOUNT across companies" in notes and "*_ENGAGEMENT" in notes and "no due date" in notes
    sql = next(e for e in kb.examples if e.id == "adra_difference_all_companies_latest").sql
    assert "UNIDENTIFIED_BALANCE_ENGAGEMENT_ABS" in sql and "LEFT JOIN lakehouse_mvpai.silver.adra_legal" in sql
    assert "PERIOD_NAME) = '" not in sql and "ENTITY_CODE" not in sql  # no period or company typed in


def test_reconciliation_statuses_and_differences_have_their_own_conditions(kb):
    states = {s.name: s.condition for s in concept(kb, "reconciliation").states}
    assert states["reviewed ok status"].endswith("= 'reviewed - ok'")
    assert states["reconciliation with a difference"].endswith("<> 0")
    assert states["finalized"] != states["approved status"]
    question = "How many unreconciled accounts are there?"
    chosen = kb.concepts_for(question, ["*"], kb.candidate_tables(question, ["*"], k=3))
    assert chosen[0][0].id == "reconciliation" and "reconciliation with a difference" in chosen[0][1]


def test_subledger_amounts_name_their_currency_and_zero_totals_are_explained(kb):
    measures = {m.name: m for m in concept(kb, "subledger_journal_line").measures}
    assert measures["functional amount"].within == "one functional currency"
    assert measures["subledger transaction amount"].within == "one transaction currency"
    for m in concept(kb, "subledger_matching").measures:
        if "line count" not in m.name:
            assert m.expression.startswith("SUM(ABS(") and m.within == "one company", m.name
    notes = " ".join(kb.notes_for(["subledger"]).split())
    assert "Signed totals cancel" in notes and "no posted status" in notes
    assert "amounts are not populated" not in notes
    assert "no net total across companies" in " ".join(kb.notes_for(["cash"]).split())


def test_running_balances_are_taken_for_one_posting_month(kb):
    for cid in ("loss_ultimates", "subledger_balance"):
        for m in concept(kb, cid).measures:
            if m.name != "month to date movement":
                assert m.within.startswith("one posting month"), (cid, m.name)
    sql = next(e for e in kb.examples if e.id == "ultimates_latest_month").sql
    assert "MAX(Posting_Year * 100 + Posting_Month)" in sql


@pytest.mark.parametrize("question, concept_id", [
    ("Show IBNR and ultimate losses", "loss_ultimates"),
    ("How many journal entries were manual versus automated?", "close_journal_entry"),
    ("What is the year to date subledger summary balance?", "subledger_balance"),
])
def test_new_fynapse_and_close_terms_are_found(kb, question, concept_id):
    """Shown to the agents; a longer ledger term in the same question may be listed before it."""
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert concept_id in [c.id for c, _ in kb.concepts_for(question, ["*"], tables)][:2], tables
    assert kb.concepts and concept(kb, concept_id).table in tables


def test_a_shorter_term_inside_a_longer_one_does_not_bring_another_area(kb):
    question = "Show cash reconciliation breaks by company"
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert kb.areas_of(question, ["*"], tables) == ["cash"]
    assert [c.id for c, _ in kb.concepts_for(question, ["*"], tables)] == ["cash_reconciliation"]


def test_the_concepts_hold_no_data_snapshot_and_the_map_is_current(kb):
    from text2sql_kit.knowledge.loader import KNOWLEDGE_DIR

    text = "".join(p.read_text(encoding="utf-8") for p in (KNOWLEDGE_DIR / "concepts").glob("*.yaml"))
    assert not re.search(r"\d{1,3}(,\d{3})+|\$\d|\d+ rows|20\d\d-\d\d-\d\d|\b(Jan|Feb|Mar|Sep|Oct|Nov) \d\d\b", text)
    written = (KNOWLEDGE_DIR / "CONCEPTS.md").read_text(encoding="utf-8")
    from finchat_agents.config import CATALOG_TOKEN

    as_written = Knowledge.load(catalog=CATALOG_TOKEN)  # the generated file keeps the tokens
    assert written.replace("\r\n", "\n") == concept_map.markdown(as_written.concepts), "run knowledge.loader --write-index"
