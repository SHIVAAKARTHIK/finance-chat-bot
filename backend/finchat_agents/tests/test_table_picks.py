"""Which tables a question gets, with and without gold, and when a simple question skips the fast path."""
from __future__ import annotations

import pytest

from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake

from .test_agents import ALL, COUNT_SQL, make_orch, route, writer

OVERDUE = "What is the overdue receivables amount by company?"
RECONS = "How many account reconciliations are open in Sep 26?"


@pytest.fixture(scope="module")
def gold():
    return Knowledge.load()


@pytest.fixture(scope="module")
def silver():
    return Knowledge.load(gold=False)


def test_a_named_concept_keeps_other_areas_out(silver, gold):
    for kb in (silver, gold):
        picked = kb.candidate_tables(RECONS, ["*"], k=kb.fast_tables)
        assert picked[0] == "silver.adra_account_facts" and {kb.tables[t].meta.domain for t in picked} == {"recon"}


def test_without_gold_a_concept_brings_all_the_tables_it_is_built_from(silver, gold):
    assert (gold.fast_tables, silver.fast_tables) == (3, 5)
    sources = [t for t in silver.silver_sources("gold.fact_ap_invoices") if t in silver.searchable()]
    picked = silver.candidate_tables("Outstanding supplier invoices by company", ["*"], k=5)
    assert len(sources) > 3 and set(sources) <= set(picked)


@pytest.mark.parametrize("name, floor", [("gold", 22), ("silver", 28)])
def test_the_verified_examples_get_their_tables(name, floor, gold, silver):
    """The number of verified questions whose correct SQL only needs picked tables. Raise the floor when it improves."""
    import sqlglot
    from sqlglot import exp

    kb, full = {"gold": gold, "silver": silver}[name], 0
    for e in gold.examples:
        need = set()
        for t in sqlglot.parse_one(e.sql, read="databricks").find_all(exp.Table):
            page = kb.resolve_table(f"{t.db}.{t.name}") if t.db else None
            if page:
                need |= {page.id} if name == "gold" or page.meta.layer != "gold" else set(kb.silver_sources(page.id))
        need &= kb.searchable()
        full += bool(need) and need <= set(kb.candidate_tables(e.question, ["*"], k=kb.fast_tables))
    assert full >= floor


def test_only_without_gold_can_tables_be_apart(silver, gold):
    assert silver.unjoined_tables(OVERDUE, silver.candidate_tables(OVERDUE, ["*"], k=5)) == ["silver.fact_cust_transactions"]
    assert gold.unjoined_tables(OVERDUE, gold.candidate_tables(OVERDUE, ["*"])) == []
    assert silver.unjoined_tables(RECONS, silver.candidate_tables(RECONS, ["*"], k=5)) == []


@pytest.mark.parametrize("on, mode", [(True, "fast->react"), (False, "fast")])
async def test_a_simple_question_whose_tables_do_not_fit_skips_the_fast_path(silver, on, mode):
    script = [fake.tool_calls([route("simple_data", OVERDUE)])]
    script += [fake.tool_call("submit_result", {"status": "answered", "answer": "Nothing is overdue."})] if on else [
        fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."})]
    orch, sql_p, _, _, sink = make_orch(silver, script, [writer("Nothing is overdue.")], fast_path_needs_joins=on)
    env = await orch.answer(OVERDUE, ALL)
    assert env.debug.mode == mode and len(sql_p.calls) == 2  # no model call is spent on the fast path
    assert bool([e for e in sink.events if e.name == "tables_do_not_fit"]) is on
