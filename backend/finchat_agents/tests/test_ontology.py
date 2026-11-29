"""The ontology: checked against the tables and joins, found from the user's words, and given to the agents."""
from __future__ import annotations

import re

import pytest

from finchat_agents.agents.fast_path import _context
from finchat_agents.agents.specialists import KnowledgeAgent, SqlAgent, format_examples
from finchat_agents.knowledge import ontology as onto
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.tools.sql_guard import guard_sql

from .fakes import make_deps
from .test_agents import ALL


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def concept(kb, cid):
    return next(c for c in kb.ontology if c.id == cid)


def test_every_state_and_measure_runs_through_the_sql_checks(kb):
    assert {c.domain for c in kb.ontology} == {"recon", "fa", "ap", "ar", "cash", "subledger", "gl"}
    for c in kb.ontology:
        table = kb.tables[c.table].meta.fqn
        for s in c.states:
            guard_sql(f"SELECT COUNT(*) FROM {table} WHERE {s.condition}", kb, ALL, 10)
        for m in c.measures:
            guard_sql(f"SELECT {m.expression} AS value FROM {table}", kb, ALL, 10)


@pytest.mark.parametrize("change, message", [
    ({"table": "silver.no_such_table"}, "has no page"),
    ({"domain": "fa"}, "belongs to 'recon'"),
    ({"states": [onto.State(name="x", means="m", condition="NOT_A_COLUMN = 1")]}, "not plain columns"),
    ({"states": [onto.State(name="x", means="m", condition="COUNT(*) > 1")]}, "must not contain an aggregate"),
    ({"measures": [onto.Measure(name="x", means="m", expression="BALANCE")]}, "must be an aggregate"),
    ({"states": [onto.State(name="x", means="m", condition="ACCOUNT_STATUS IN (SELECT 1 FROM y)")]}, "sub-query"),
    ({"fields": [onto.FieldRef(name="x", means="m", columns=["MISSING"])]}, "no such columns"),
    ({"relations": [onto.Relation(to="nothing", means="m")]}, "does not exist"),
    ({"relations": [onto.Relation(to="recon_period", means="m", join="account_fact_to_account")]}, "does not connect"),
])
def test_a_concept_that_disagrees_with_the_data_model_is_rejected(kb, change, message):
    broken = concept(kb, "reconciliation").model_copy(update=change)
    others = [c for c in kb.ontology if c.id != "reconciliation"]
    assert any(message in e for e in onto.validate([broken, *others], kb)), onto.validate([broken, *others], kb)


def test_a_term_is_defined_in_one_place_only(kb):
    from finchat_agents.knowledge.models import GlossaryEntry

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
    ctx = type("Ctx", (), {"user": ALL})()
    text = await KnowledgeAgent.extra_context(agent, "Which reconciliations are outstanding?", ctx)
    assert "ontology" in text and "lower(trim(ACCOUNT_STATUS)) <> 'approved'" in text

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


def test_a_shorter_term_inside_a_longer_one_does_not_bring_another_area(kb):
    question = "Show cash reconciliation breaks by company"
    tables = kb.candidate_tables(question, ["*"], k=3)
    assert kb.areas_of(question, ["*"], tables) == ["cash"]
    assert [c.id for c, _ in kb.concepts_for(question, ["*"], tables)] == ["cash_reconciliation"]


def test_the_ontology_holds_no_data_snapshot_and_the_map_is_current(kb):
    from finchat_agents.knowledge.loader import KNOWLEDGE_DIR

    text = "".join(p.read_text(encoding="utf-8") for p in (KNOWLEDGE_DIR / "ontology").glob("*.yaml"))
    assert not re.search(r"\d{1,3}(,\d{3})+|\$\d|\d+ rows|20\d\d-\d\d-\d\d|\b(Jan|Feb|Mar|Sep|Oct|Nov) \d\d\b", text)
    written = (KNOWLEDGE_DIR / "ONTOLOGY.md").read_text(encoding="utf-8")
    assert written.replace("\r\n", "\n") == onto.markdown(kb.ontology), "run knowledge.loader --write-index"
