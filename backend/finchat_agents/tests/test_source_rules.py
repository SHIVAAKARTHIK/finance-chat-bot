"""SQL_SOURCE_RULES: tables that hold only some companies, and the usual filter of a table. Off = nothing changes."""
from __future__ import annotations

import pytest

from finchat_agents.agents.answer_checks import query_pattern, trust_label
from finchat_agents.agents.policy import policy_text
from finchat_agents.config import Settings
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.knowledge.models import SourceRule
from text2sql_kit.runtime.tools import RunContext, ToolError
from text2sql_kit.tools.run_sql import SqlResult, execute_guarded
from text2sql_kit.tools.sql_guard import GuardError, guard_sql
from text2sql_kit.tracing.tracer import Tracer

from .fakes import make_deps
from .test_agents import ALL, FACTS

C = "lakehouse_mvpai"
REG, BOOKS, TRANS = f"{C}.gold.fa_asset_register", f"{C}.silver.dim_fixed_asset_books", f"{C}.silver.fact_asset_master_transactions"


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def run(sql, kb, on=True):
    return guard_sql(sql, kb, ALL, 1000, source_rules=on)


def test_off_changes_nothing(kb):
    assert not Settings(_env_file=None).sql_source_rules
    for sql in (f"SELECT SUM(NBV) AS n FROM {REG}", f"SELECT COUNT(*) AS n FROM {BOOKS}"):
        g = run(sql, kb, on=False)
        assert "Open" not in g.sql and g.notes == [] and g.skipped == []


# ---------------------------------------------------------------- a table that holds only some companies

@pytest.mark.parametrize("sql", [
    f"SELECT SUM(NBV) FROM {REG} WHERE LEGAL_ENTITY = '100'",
    f"SELECT SUM(NBV) FROM {REG} r WHERE '100' = UPPER(TRIM(r.LEGAL_ENTITY))",
    f"SELECT SUM(NBV) FROM {REG} WHERE CAST(LEGAL_ENTITY AS STRING) IN ('100', '561') AND NBV > 0",
    f"SELECT SUM(NBV) FROM {REG} WHERE (LEGAL_ENTITY = '100' OR LEGAL_ENTITY = '561')",
    f"SELECT SUM(r.NBV) FROM {BOOKS} b JOIN {REG} r ON r.ASSET_ID = b.FIXED_ASSET_NUMBER AND r.LEGAL_ENTITY = '100' WHERE b.STATUS = 'Open'",
])
def test_a_named_company_passes(kb, sql):
    assert run(sql, kb).notes == []


@pytest.mark.parametrize("where", [
    "", "WHERE NBV > 0", "WHERE LEGAL_ENTITY <> '100'", "WHERE LEGAL_ENTITY NOT IN ('100')", "WHERE NOT LEGAL_ENTITY = '100'",
    "WHERE LEGAL_ENTITY LIKE '1%'", "WHERE LEGAL_ENTITY IS NOT NULL", "WHERE LEGAL_ENTITY = '100' OR NBV > 0",
    f"WHERE LEGAL_ENTITY IN (SELECT DATA_AREA_ID FROM {BOOKS} WHERE STATUS = 'Open')",
])
def test_without_a_named_company_it_is_refused(kb, where):
    with pytest.raises(GuardError, match="holds only some") as e:
        run(f"SELECT SUM(NBV) AS n FROM {REG} {where}", kb)
    assert BOOKS in str(e.value) and TRANS in str(e.value) and "LEGAL_ENTITY" in str(e.value)


@pytest.mark.parametrize("sql", [
    f"SELECT COUNT(DISTINCT LEGAL_ENTITY) FROM {REG}",
    f"WITH r AS (SELECT * FROM {REG}) SELECT SUM(NBV) FROM r",
    f"SELECT SUM(NBV) FROM {REG} WHERE LEGAL_ENTITY = '100' UNION ALL SELECT SUM(NBV) FROM {REG}",
    # the condition of this outer join keeps every row of the register
    f"SELECT SUM(r.NBV) FROM {REG} r LEFT JOIN {BOOKS} b ON r.ASSET_ID = b.FIXED_ASSET_NUMBER AND r.LEGAL_ENTITY = '100' AND b.STATUS = 'Open'",
])
def test_every_select_is_checked(kb, sql):
    with pytest.raises(GuardError, match="holds only some"):
        run(sql, kb)


@pytest.mark.parametrize("sql", [
    f"SELECT LEGAL_ENTITY, SUM(NBV) FROM {REG} GROUP BY LEGAL_ENTITY", f"SELECT LEGAL_ENTITY AS c, SUM(NBV) FROM {REG} GROUP BY 1",
    f"SELECT TRIM(LEGAL_ENTITY) AS c, SUM(NBV) FROM {REG} GROUP BY c",
])
def test_a_list_by_company_runs_with_a_note(kb, sql):
    assert "not the complete picture" in run(sql, kb).notes[0]


def test_note_mode_runs_the_query(kb):
    import copy

    other = copy.copy(kb)
    other.source_rules = {"gold.fa_asset_register": [SourceRule(table="gold.fa_asset_register", kind="partial_coverage", mode="note", reason="x.")]}
    assert len(run(f"SELECT SUM(NBV) FROM {REG}", other).notes) == 1


# ---------------------------------------------------------------- the usual filter

@pytest.mark.parametrize("sql,expected", [
    (f"SELECT COUNT(*) AS n FROM {BOOKS}", "WHERE STATUS = 'Open'"),
    (f"SELECT COUNT(*) AS n FROM {BOOKS} AS b WHERE b.DATA_AREA_ID = '1' OR b.DATA_AREA_ID = '2'",
     "WHERE (b.DATA_AREA_ID = '1' OR b.DATA_AREA_ID = '2') AND b.STATUS = 'Open'"),
])
def test_the_filter_is_added_to_a_simple_query(kb, sql, expected):
    g = run(sql, kb)
    assert expected in g.sql and g.notes[0].startswith("Filter added: STATUS = 'Open'") and g.sql.endswith("LIMIT 1000")


@pytest.mark.parametrize("sql", [
    f"SELECT COUNT(*) FROM {BOOKS} WHERE STATUS = 'Sold'", f"SELECT STATUS, COUNT(*) FROM {BOOKS} GROUP BY STATUS",
    f"SELECT COUNT(*) FROM {BOOKS} b JOIN {TRANS} t ON b.FIXED_ASSET_NUMBER = t.FIXED_ASSET_NUMBER WHERE b.STATUS IN ('Open', 'Sold')",
])
def test_a_query_that_uses_the_column_is_left_alone(kb, sql):
    g = run(sql, kb)
    assert g.sql.count("STATUS") == sql.count("STATUS") and not any("Filter added" in n for n in g.notes)


@pytest.mark.parametrize("sql", [
    f"SELECT COUNT(*) FROM {BOOKS} b JOIN {TRANS} t ON b.FIXED_ASSET_NUMBER = t.FIXED_ASSET_NUMBER",
    f"WITH b AS (SELECT * FROM {BOOKS}) SELECT COUNT(*) FROM b",
    f"SELECT COUNT(*) FROM {BOOKS} UNION ALL SELECT COUNT(*) FROM {FACTS}",
    f"SELECT COUNT(*) FROM {BOOKS} WHERE DATA_AREA_ID IN (SELECT DATA_AREA_ID FROM {TRANS})",
])
def test_a_query_with_more_parts_must_add_it_itself(kb, sql):
    with pytest.raises(GuardError, match="needs the filter STATUS = 'Open'"):
        run(sql, kb)


# ---------------------------------------------------------------- around it

async def test_only_the_queries_of_a_question_are_judged(kb):
    deps, server = make_deps(kb=kb, sql_source_rules=True)
    sql = f"SELECT SUM(NBV) AS n FROM {REG}"
    with pytest.raises(ToolError, match="holds only some"):
        await execute_guarded(sql, deps, ALL, RunContext(tracer=Tracer([])))
    await execute_guarded(sql, deps, ALL)  # lookups of stored values and the summary job read the whole table
    result = await execute_guarded(f"SELECT COUNT(*) AS n FROM {BOOKS}", deps, ALL, RunContext(tracer=Tracer([])))
    assert "STATUS = 'Open'" in result.sql and "Filter added" in result.for_model()["notes"][0]


def test_our_own_examples_follow_the_rules(kb):
    assert set(kb.source_rules) == {"gold.fa_asset_register", "silver.dim_fixed_asset_books"}
    for e in kb.examples:
        g = run(e.sql, kb)
        assert not g.skipped and not any("Filter added" in n for n in g.notes), e.id


def test_a_wrong_rules_file_stops_the_start(kb):
    import copy

    other = copy.copy(kb)
    other.source_rules = {}
    base = {"table": "silver.dim_fixed_asset_books", "kind": "default_filter", "reason": "x"}
    for bad, word in ((base | {"table": "silver.nope"}, "no such table"), (base | {"condition": "STATUSS = 'Open'"}, "STATUSS"),
                      (base, "needs a condition"), (base | {"kind": "other"}, "kind"),
                      (base | {"kind": "partial_coverage", "use_instead": ["silver.nope"]}, "use_instead")):
        assert word in " ".join(other.add_source_rules([bad]))


def test_a_check_that_could_not_read_the_query_costs_the_best_label(kb, monkeypatch):
    from text2sql_kit.tools import source_rules

    def fail(root):
        raise ValueError

    r = SqlResult(sql=f"SELECT COUNT(*) FROM {BOOKS} WHERE STATUS = 'Open'", row_count=1, tables=[BOOKS])
    patterns = {query_pattern(r.sql, kb, 1000)}
    assert trust_label([r], patterns, kb, 1000, doubts=False) == "verified_pattern"
    monkeypatch.setattr(source_rules, "traverse_scope", fail)
    g = run(r.sql, kb)
    assert g.skipped == ["source rules"] and run(f"SELECT COUNT(*) FROM {FACTS}", kb).skipped == []
    assert trust_label([r.model_copy(update={"skipped_checks": g.skipped})], patterns, kb, 1000, doubts=False) == "checked"


def test_the_shared_rules_mention_it():
    assert "usual filter" in policy_text(Settings(_env_file=None, sql_source_rules=True)) and "usual filter" not in policy_text(Settings(_env_file=None))


def test_without_gold_no_gold_example_is_shown():
    off = Knowledge.load(gold=False)
    for e in off.examples:
        for domains in (None, ["*"]):
            assert not any(t.startswith("gold.") for hit in off.similar_examples(e.question, domains=domains) for t in hit.tables), e.id


def test_every_instance_uses_silver_only():
    from finchat_agents.config import ENVIRONMENTS_DIR
    import yaml

    files = {f.name: yaml.safe_load(f.read_text(encoding="utf-8")) for f in ENVIRONMENTS_DIR.glob("*.example.yaml")}
    assert files.pop("base.example.yaml")["gold_required"] is False and not any("gold_required" in f for f in files.values())
