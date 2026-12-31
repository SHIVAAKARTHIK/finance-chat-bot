"""The switches for finding the right tables, columns and values: each one off (nothing changes) and on. Fake models and data only."""
from __future__ import annotations

import copy
import json
import os

import pytest

from finchat_agents.agents.table_plan import plan_in_code
from finchat_agents.config import Settings
from text2sql_kit.access import Role, UserAccess
from text2sql_kit.agents import SqlAgent
from text2sql_kit.knowledge.loader import Knowledge, KnowledgeError
from text2sql_kit.knowledge.prune import KEEP_AT_LEAST, needed_columns, prune_columns
from text2sql_kit.knowledge.values import ValueIndex, value_hints
from text2sql_kit.llm import fake
from text2sql_kit.runtime.tools import ToolContext, ToolError
from text2sql_kit.tools import build_data_tools
from text2sql_kit.tools.build_values import build, build_file, indexed_columns
from text2sql_kit.tools.catalog import ASKED_KEY, visible_table
from text2sql_kit.tools.run_sql import make_run_sql_tool
from text2sql_kit.tools.sql_guard import GuardError, guard_sql, unknown_values

from .fakes import L, S, FakeMcpServer, make_deps
from .test_agents import ALL, COUNT_SQL, FACTS, make_orch, route, writer

STATUS = "silver.adra_account_facts"
COMPANY = "silver.adra_legal_entity_dimensions"
PERIODS = "silver.adra_period_dimensions"
WIDE = "silver.fact_ledger_journal_lines"
ASSETS = "What is the total book value of fixed assets by asset class?"
RECON_ONLY = UserAccess(user_id="r", role=Role(name="recon", domains=["recon"]))


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def switched(kb: Knowledge, **settings) -> Knowledge:
    return copy.copy(kb).use(Settings(_env_file=None, **settings))  # the shared one is not changed


@pytest.fixture
def index_file(tmp_path, kb):
    path = tmp_path / "values.json"
    path.write_text(json.dumps({"built": "2026-12-01", "catalog": Settings(_env_file=None).databricks_catalog, "tables": {
        STATUS: {"ACCOUNT_STATUS": ["Not prepared", "Approved "]},
        COMPANY: {"ENTITY_NAME": ["100-Northwind", "Cars USA Shipping, LLC"], "ENTITY_CODE": ["UK03", "10", "561"]},
        PERIODS: {"PERIOD_NAME": ["Feb 25", "Oct 26"]}}}), encoding="utf-8")
    return path


def test_every_switch_is_off_by_default(kb):
    s = Settings(_env_file=None)
    assert not any(getattr(s, n) for n in ("sql_allowed_layers", "examples_by_relevance", "prune_columns_enabled", "sql_check_values",
                                           "resolve_values_enabled", "catalog_plan_in_code_enabled", "catalog_plan_handoff_enabled"))
    off = switched(kb)
    assert off.values is None and off.searchable() == kb.searchable() and off.rules == kb.rules
    assert "find_value" not in build_data_tools(make_deps(kb=off)[0])


# ---------------------------------------------------------------------------------------------------- layers


def test_only_the_named_layers_are_used(kb):
    gold = next(t for t in sorted(kb.searchable()) if t.startswith("gold."))
    for allowed, seen, refused in (("silver", STATUS, gold), ("gold", gold, STATUS)):
        only = switched(kb, sql_allowed_layers=allowed)
        assert {only.tables[t].meta.layer for t in only.searchable()} == {allowed}
        guard_sql(f"SELECT COUNT(*) FROM {only.tables[seen].meta.fqn}", only, ALL, 10)
        with pytest.raises(GuardError, match="switched off"):
            guard_sql(f"SELECT COUNT(*) FROM {only.tables[refused].meta.fqn}", only, ALL, 10)
        with pytest.raises(ToolError, match="switched off"):
            visible_table(make_deps(kb=only)[0], ALL, refused)
    with pytest.raises(KnowledgeError, match="slver"):
        switched(kb, sql_allowed_layers="slver")


# ---------------------------------------------------------------------------------------------------- examples


def test_only_examples_that_fit_are_shown(kb):
    fit = switched(kb, examples_by_relevance=True)
    assert len(kb.similar_examples(ASSETS)) == 3
    close = fit.similar_examples(ASSETS)
    assert len(close) == 1 and "book value" in close[0].question
    assert fit.similar_examples("What is the weather like in the mountains?") == []
    for e in kb.examples:  # an example always finds itself
        assert e.question in [x.question for x in fit.similar_examples(e.question)]


def test_names_and_months_do_not_count_as_a_match(kb):
    q = "How many accounts are not finalized"
    assert kb.example_fit(f"{q} for Zyxcorp?", f"{q} at Qwertz?") == pytest.approx(1.0)


# ---------------------------------------------------------------------------------------------------- wide tables


def test_a_wide_table_shows_the_columns_that_matter(kb):
    on = switched(kb, prune_columns_enabled=True)
    page = on.tables[WIDE]
    column = page.columns[-1].name
    assert prune_columns(kb, page, page.body, "x") == page.body  # off
    short = prune_columns(on, page, page.body, f"what about {column.replace('_', ' ').lower()}")
    rows = {c.name for c in page.columns if f"\n| `{c.name}` |" in short}
    assert len(short) < 0.75 * len(page.body) and KEEP_AT_LEAST <= len(rows) < len(page.columns)
    assert column in rows and needed_columns(on, page) <= {r.upper() for r in rows}
    assert all(c.name in short for c in page.columns)  # none is hidden
    small = on.tables[STATUS]
    assert prune_columns(on, small, small.body, "status") == small.body


async def test_describe_table_shortens_and_full_does_not(kb, make_ctx):
    tool = build_data_tools(make_deps(kb=switched(kb, prune_columns_enabled=True))[0])["describe_table"]
    ctx = make_ctx()
    ctx.user, ctx.extras[ASKED_KEY] = ALL, "journal lines by account"
    tctx = ToolContext(run=ctx, agent="a", step=1, call_id="c")
    assert "names only" in (await tool.handler({"table": WIDE}, tctx))["page"]
    assert "names only" not in (await tool.handler({"table": WIDE, "detail": "full"}, tctx))["page"]


# ---------------------------------------------------------------------------------------------------- stored values


def test_the_switches_need_a_file():
    with pytest.raises(ValueError, match="VALUE_INDEX_FILE"):
        Settings(_env_file=None, sql_check_values=True)


@pytest.mark.parametrize("where, wrong", [
    ("ACCOUNT_STATUS = 'Approved '", []),
    ("ACCOUNT_STATUS = 'Approved'", ["Approved"]),  # stored with a space at the end
    ("trim(ACCOUNT_STATUS) = 'Approved'", []),
    ("lower(trim(f.ACCOUNT_STATUS)) = 'approved'", []),
    ("lower(trim(f.ACCOUNT_STATUS)) = 'Approved'", ["Approved"]),  # can never match
    ("lower(trim(f.ACCOUNT_STATUS)) = lower('APPROVED')", []),
    ("trim(ACCOUNT_STATUS) IN ('Approved', 'Aproved')", ["Aproved"]),
    ("'Open' = trim(ACCOUNT_STATUS)", ["Open"]),
    ("BALANCE = '5'", []),  # not in the index
    ("ACCOUNT_STATUS <> 'Open'", []),
    ("ACCOUNT_STATUS LIKE '%zzz%'", []),
])
def test_filters_are_compared_with_the_stored_values(kb, index_file, where, wrong):
    on = switched(kb, sql_check_values=True, value_index_file=str(index_file))
    assert [v for _, _, v, _ in unknown_values(f"SELECT COUNT(*) FROM {FACTS} f WHERE {where}", on)] == wrong


def test_joined_and_nested_filters_are_traced_to_their_table(kb, index_file):
    on = switched(kb, sql_check_values=True, value_index_file=str(index_file))
    company, period = (on.tables[t].meta.fqn for t in (COMPANY, PERIODS))
    sql = (f"WITH x AS (SELECT f.* FROM {FACTS} f JOIN {company} c ON f.LEGAL_ENTITY_KEY = c.LEGAL_ENTITY_KEY AND ENTITY_CODE = 'UK9') "
           f"SELECT COUNT(*) FROM x JOIN {period} p ON x.PERIOD_KEY = p.PERIOD_KEY WHERE p.PERIOD_NAME = 'Fen 25' AND x.ACCOUNT_STATUS = 'z'")
    found = {(c, v): close for _, c, v, close in unknown_values(sql, on)}
    assert set(found) == {("ENTITY_CODE", "UK9"), ("PERIOD_NAME", "Fen 25")} and found["PERIOD_NAME", "Fen 25"][0] == "Feb 25"


async def test_a_value_that_does_not_exist_is_refused_once(kb, index_file, make_ctx):
    sql = f"SELECT COUNT(*) AS n FROM {FACTS} WHERE trim(ACCOUNT_STATUS) = 'Aproved'"
    for on in (False, True):
        deps, server = make_deps(kb=switched(kb, sql_check_values=on, value_index_file=str(index_file)))
        ctx = make_ctx()
        ctx.user = ALL
        tctx = ToolContext(run=ctx, agent="sql_agent", step=1, call_id="c")
        if on:
            with pytest.raises(ToolError, match="no value 'Aproved'.*'Approved '"):
                await make_run_sql_tool(deps).handler({"sql": sql}, tctx)
            assert server.queries == []
        assert (await make_run_sql_tool(deps).handler({"sql": sql}, tctx)).rows == [[97]]


def test_words_of_the_question_are_found_as_stored_values(kb, index_file):
    on = switched(kb, resolve_values_enabled=True, value_index_file=str(index_file))
    hints = "\n".join(value_hints(on, "top 10 not prepared accounts of Cars USA Shipping LLC and uk3 in Feb 25", [STATUS], None))
    for value in ("ACCOUNT_STATUS holds 'Not prepared'", "'Cars USA Shipping, LLC'", "'UK03'", "'Feb 25'"):
        assert value in hints
    assert "'10'" not in hints
    assert value_hints(kb, "not prepared", [STATUS], None) == []  # off
    assert value_hints(on, "not prepared", [STATUS], ["subledger"]) == []  # outside the user's areas


async def test_find_value_only_shows_what_the_user_may_see(kb, index_file, make_ctx):
    on = switched(kb, resolve_values_enabled=True, value_index_file=str(index_file))
    tool = build_data_tools(make_deps(kb=on)[0])["find_value"]
    other = UserAccess(user_id="o", role=Role(name="o", domains=["subledger"]))
    for user, n in ((RECON_ONLY, 1), (other, 0)):
        ctx = make_ctx()
        ctx.user = user
        assert len((await tool.handler({"text": "approved"}, ToolContext(run=ctx, agent="a", step=1, call_id="c")))["found"]) == n


def test_a_new_file_is_picked_up_and_a_bad_one_is_ignored(index_file, kb):
    now = [0.0]
    index = ValueIndex(index_file, catalog=Settings(_env_file=None).databricks_catalog, reload_s=60, clock=lambda: now[0])
    assert index.values(STATUS, "account_status") == ["Not prepared", "Approved "]
    data = json.loads(index_file.read_text(encoding="utf-8"))
    data["tables"][STATUS]["ACCOUNT_STATUS"].append("Rejected")
    index_file.write_text(json.dumps(data), encoding="utf-8")
    assert len(index.values(STATUS, "ACCOUNT_STATUS")) == 2  # not looked at yet
    now[0] = 61
    assert len(index.values(STATUS, "ACCOUNT_STATUS")) == 3
    for text in ("{broken", json.dumps({**data, "catalog": "another"})):
        index_file.write_text(text, encoding="utf-8")
        now[0] += 61
        assert len(index.values(STATUS, "ACCOUNT_STATUS")) == 3  # what was read before stays
    assert ValueIndex(index_file.with_name("none.json"), catalog="c").values(STATUS, "ACCOUNT_STATUS") is None


async def test_the_index_is_built_with_guarded_queries(kb, tmp_path):
    def answers(sql):
        if n := sql.lower().count("approx_count_distinct"):
            return [(f"n{i}", L) for i in range(n)], [[2 if i % 2 == 0 else 9999 for i in range(n)]]
        if "PERIOD_NAME" in sql:
            raise ValueError("table is away")
        return [("value", S)], [["b"], ["mail someone@example.com" if "ACCOUNT_STATUS" in sql else "a"]]

    class Clean:
        enabled = staticmethod(lambda name: name == "content_safety")

    deps, server = make_deps(FakeMcpServer(answers), kb=kb, value_index_max_values=5)
    deps.guardrails = Clean()
    index, failed = await build(deps)
    assert PERIODS in failed  # one table that fails does not stop the others
    assert index["tables"] and all(v == ["a", "b"] for c in index["tables"].values() for v in c.values())
    assert "ACCOUNT_STATUS" not in index["tables"].get(STATUS, {})  # a contact detail was removed: not kept
    assert all(q.lstrip().upper().startswith("SELECT") for q in server.queries)
    for table in kb.tables.values():
        assert not [c.name for c in indexed_columns(table) if c.pii]
    path = tmp_path / "new" / "values.json"
    assert "saved in values.json" in await build_file(deps, path)
    before = path.read_text(encoding="utf-8")
    broken, _ = make_deps(FakeMcpServer(lambda sql: (_ for _ in ()).throw(ValueError("down"))), kb=kb)
    with pytest.raises(SystemExit, match="was not changed"):
        await build_file(broken, path)
    assert path.read_text(encoding="utf-8") == before and os.listdir(path.parent) == ["values.json"]


# ---------------------------------------------------------------------------------------------------- the table plan


def test_a_plan_is_made_only_when_the_tables_are_certain(kb):
    plan = plan_in_code(kb, ASSETS, None)
    assert plan is not None and len(plan["tables"]) == 1 and plan["columns"]
    assert plan_in_code(kb, "Show me something about our numbers", None) is None
    assert plan_in_code(kb, "Compare fixed assets with account reconciliations", None) is None  # two business areas
    assert plan_in_code(kb, ASSETS, ["recon"]) is None  # not the user's area
    page = kb.resolve_table(plan["tables"][0])
    assert not [c for c in page.columns if c.pii and any(f".{c.name}:" in line for line in plan["columns"])]


async def test_the_plan_replaces_the_catalog_agent_once_and_reaches_the_sql_agent(kb, index_file):
    ask = lambda call: fake.tool_call("ask_catalog_agent", {"task": ASSETS}, call_id=call)  # noqa: E731
    own = {"answer": "Use the register.", "tables": ["the table the catalog agent chose"], "columns": [], "joins": []}
    script = [
        fake.tool_calls([route("complex", ASSETS)]), ask("a"), ask("b"),
        fake.tool_call("submit_result", own),  # the second time the catalog agent itself runs
        fake.tool_call("ask_sql_agent", {"task": ASSETS}, call_id="c"),
        fake.tool_call("run_sql", {"sql": COUNT_SQL}),
        fake.tool_call("submit_result", {"answer": "97", "status": "ok", "result_ids": ["r1"], "explanation": "Counted."}),
        fake.tool_call("submit_result", {"status": "answered", "answer": "97 assets.", "result_ids": ["r1"]}),
    ]
    orch, sql_p, _, _, _ = make_orch(kb, script, [writer("There are 97 assets.")], catalog_plan_in_code_enabled=True,
                                     catalog_plan_handoff_enabled=True)
    env = await orch.answer(ASSETS, ALL)
    assert env.status == "answered"
    sql_task = next(c for c in sql_p.calls if "run_sql" in c["tools"])["messages"][0].text
    assert "exactly as written" in sql_task and "the table the catalog agent chose" in sql_task
    assert plan_in_code(kb, ASSETS, None)["tables"][0] in sql_task
    assert sum("search_tables" in c["tools"] for c in sql_p.calls) == 1


async def test_without_the_switches_the_sql_agent_gets_no_plan(kb, make_ctx):
    orch, *_ = make_orch(kb, [], [])
    ctx = make_ctx()
    ctx.user = ALL
    assert isinstance(orch.sql_agent, SqlAgent)
    assert "Table plans" not in (await orch.sql_agent.extra_context(ASSETS, ctx) or "")
