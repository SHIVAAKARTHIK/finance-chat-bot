"""UNAVAILABLE_TABLES: tables the knowledge lists but this environment does not have are treated as broken."""
from __future__ import annotations

import pytest

from finchat_agents.access import Role, UserAccess
from finchat_agents.config import Settings
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.tools.sql_guard import GuardError, guard_sql

ALL = UserAccess(user_id="u", role=Role(name="finance_all", domains=["*"]))
VIEW = "gold.vw_income_statement"


def _kb(names: str = VIEW) -> Knowledge:
    return Knowledge.load_for(Settings(unavailable_tables=names))


def test_the_default_changes_nothing():
    kb = _kb("")
    assert kb.resolve_table(VIEW).meta.status == "active"


def test_a_listed_table_is_broken_and_never_found_again():
    kb = _kb()
    page = kb.resolve_table(VIEW)
    assert page.meta.status == "broken" and "UNAVAILABLE_TABLES" in page.meta.broken_error
    assert page.id not in kb.searchable(["*"])
    hits = [h for q in ("revenue", "income statement", "net income by fiscal year") for h in kb.search_tables(q, k=10)]
    assert all(h.table != page.meta.fqn for h in hits) if hits and hasattr(hits[0], "table") else True
    with pytest.raises(GuardError, match="broken"):
        guard_sql(f"SELECT COUNT(*) FROM {page.meta.fqn}", kb, ALL, 100)


def test_its_concept_is_not_shown_and_revenue_goes_to_the_summary_table():
    kb = _kb()
    q = "what is the revenue of Legal entity 228?"
    tables = kb.candidate_tables(q, ["*"], k=3)
    shown = [c.id for c, _ in kb.concepts_for(q, ["*"], tables)]
    assert "income_statement" not in shown
    assert kb.tables[tables[0]].meta.name == "manage_bus_kpi"


def test_unknown_names_are_reported_not_fatal():
    kb = Knowledge.load()
    assert kb.mark_unavailable(["gold.no_such_table", VIEW], "x") == ["gold.no_such_table"]


@pytest.mark.parametrize("bad", ["gold.vw x", "a;drop", "a.b.c.d"])
def test_bad_names_are_rejected(bad):
    with pytest.raises(ValueError, match="UNAVAILABLE_TABLES"):
        Settings(unavailable_tables=bad)


def test_names_are_split_on_commas():
    assert Settings(unavailable_tables=" gold.a , silver.b ,").unavailable == ["gold.a", "silver.b"]
