"""The checks on queries and answers that are off by default: each one off (nothing changes) and on. Fake models and data only."""
from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

import pytest

from finchat_agents.agents.answer_checks import disagreements, gap_caveats, query_pattern, trust_label
from finchat_agents.agents.number_refs import fill, show_value
from finchat_agents.agents.supervisor import Gap, SupervisorDraft
from finchat_agents.config import Settings
from finchat_agents.integration.ui_contract import to_ui_body
from finchat_agents.storage.records import final_message_row
from finchat_agents.tools.freshness import Freshness
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake
from text2sql_kit.runtime.tools import ToolContext, ToolError
from text2sql_kit.tools.run_sql import AREAS_KEY, FAILED_KEY, SqlResult, make_run_sql_tool, register_result
from text2sql_kit.tools.sql_guard import GuardError, guard_sql
from text2sql_kit.tracing.events import utcnow

from .fakes import FakeMcpServer, data_responder, make_deps
from .test_agents import ALL, COUNT_SQL, FACTS, make_orch, route, writer

Q = "How many account reconciliations are there?"
PERIODS = FACTS.replace("adra_account_facts", "adra_period_dimensions")
OTHER_AREA = FACTS.replace("adra_account_facts", "fact_fynapse_slr_journals")


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def simple(answer="There are 97 account reconciliations.", *more):
    return ([fake.tool_calls([route("simple_data")]), fake.tool_call("submit_sql", {"sql": COUNT_SQL, "explanation": "Counted."})],
            [writer(answer), *more])


def test_every_switch_is_off_by_default():
    s = Settings(_env_file=None)
    assert not any(getattr(s, n) for n in (
        "sql_check_columns", "sql_routed_tables", "sql_problem_cap", "number_placeholders_enabled", "typed_gaps_enabled",
        "cited_numbers_enforce_enabled", "gap_check_enabled", "disagreement_flags_enabled", "trust_label_enabled", "data_as_of_enabled"))


# ---------------------------------------------------------------------------------------------------- queries


@pytest.mark.parametrize("sql, wrong", [
    ("SELECT BALANC FROM {f}", "BALANC"),
    ("SELECT f.BALANCE, p.NOPE FROM {f} f JOIN {p} p ON f.PERIOD_KEY = p.PERIOD_KEY", "NOPE"),
    ("WITH x AS (SELECT BALANCE AS b FROM {f}) SELECT c FROM x", "C"),
    ("SELECT 1 FROM {f} f WHERE EXISTS (SELECT 1 FROM {p} p WHERE p.PERIOD_KEY = f.WRONG)", "WRONG"),
    ("SELECT BALANCE FROM {f} UNION ALL SELECT PERIOD_NAM FROM {p}", "PERIOD_NAM"),
    ("WITH x AS (SELECT * FROM {f}) SELECT whatever FROM x", None),
    ("SELECT BALANCE AS b, COUNT(*) FROM {f} GROUP BY b ORDER BY b", None),
    ("SELECT v FROM {f} LATERAL VIEW explode(split(BALANCE, ',')) t AS v", None),
    ("WITH x(b) AS (SELECT BALANCE FROM {f}) SELECT b, (SELECT MAX(PERIOD_END) FROM {p}) FROM x", None),
])
def test_a_column_that_does_not_exist_is_refused(kb, sql, wrong):
    sql = sql.format(f=FACTS, p=PERIODS)
    guard_sql(sql, kb, ALL, 1000)  # off: the database would report it
    if wrong is None:
        guard_sql(sql, kb, ALL, 1000, columns=True)
    else:
        with pytest.raises(GuardError, match=f"Column {wrong} does not exist"):
            guard_sql(sql, kb, ALL, 1000, columns=True)


def test_every_example_query_passes_the_column_check(kb):
    assert len(kb.examples) > 20
    for e in kb.examples:
        guard_sql(e.sql, kb, ALL, 1000, columns=True)


async def run_sql(deps, ctx, sql):
    return await make_run_sql_tool(deps).handler({"sql": sql}, ToolContext(run=ctx, agent="sql_agent", step=1, call_id="c"))


async def test_a_table_of_another_area_is_refused_once(kb, make_ctx):
    sql = f"SELECT COUNT(*) AS n FROM {OTHER_AREA}"
    for on in (False, True):
        deps, server = make_deps(kb=kb, sql_routed_tables=on)
        ctx = make_ctx()
        ctx.user = ALL
        ctx.extras[AREAS_KEY] = {"recon"}
        if on:
            with pytest.raises(ToolError, match="send the same query again"):
                await run_sql(deps, ctx, sql)
            assert server.queries == []
        assert (await run_sql(deps, ctx, sql)).rows == [[97]]
        assert (await run_sql(deps, ctx, COUNT_SQL)).rows == [[97]]


async def test_no_more_queries_after_too_many_problems(kb, make_ctx):
    deps, server = make_deps(kb=kb, sql_problem_cap=2)
    ctx = make_ctx()
    ctx.user = ALL
    ctx.extras[FAILED_KEY] = [("SELECT 1", "refused")]
    assert (await run_sql(deps, ctx, COUNT_SQL)).row_count
    register_result(ctx, SqlResult(columns=["n"], rows=[], row_count=0))
    with pytest.raises(ToolError, match="No more queries"):
        await run_sql(deps, ctx, COUNT_SQL)
    assert len(server.queries) == 1


async def test_the_areas_come_from_the_question(kb):
    orch, *_ = make_orch(kb, *simple(), sql_routed_tables=True, sql_check_columns=True)
    env = await orch.answer(Q, ALL)
    assert env.status == "answered" and not env.debug.sql_not_run


# ---------------------------------------------------------------------------------------------------- numbers


@pytest.mark.parametrize("value, column, text", [
    (5400000.5, "AMOUNT", "5,400,000.50"), (97, "n", "97"), (-1234, "total", "-1,234"), (2026, "FISCAL_YEAR", "2026"),
    (109010, "ACCOUNT_NUMBER", "109010"), (0.1234, "share", "0.1234"), ("Approved", "STATUS", "Approved"), (12345, "ACCOUNT_BALANCE", "12,345"),
])
def test_how_a_filled_value_looks(value, column, text):
    assert show_value(value, column) == text


def test_references_are_filled_and_wrong_ones_named():
    store = {"r1": SqlResult(columns=["ENTITY", "Total due"], rows=[["UK07", 1500.0], ["UK03", None]], row_count=2)}
    text, unknown = fill("{{r1.1.entity}} owes {{ r1.1.Total due }}; {{r1.2.Total due}} {{r1.3.ENTITY}} {{r9.1.x}} {{x}}", store)
    assert text.startswith("UK07 owes 1,500;") and len(unknown) == 4


async def test_the_writer_names_the_cell_and_code_fills_it(kb):
    orch, _, resp, *_ = make_orch(kb, *simple("There are {{r1.1.n}} account reconciliations."), number_placeholders_enabled=True)
    env = await orch.answer(Q, ALL)
    assert env.answer == "There are 97 account reconciliations." and not env.debug.unsupported_numbers
    facts = json.loads(resp.calls[0]["messages"][0].text.split("\n\n", 1)[1])["query_results"][0]
    assert facts["result_id"] == "r1" and facts["rows"] == [{"row": 1, "n": 97}]
    assert "Figures as references" in orch.writer.agent.system_prompt


async def test_a_wrong_reference_is_corrected_or_reported_and_never_shown(kb):
    wrong = "There are {{r1.7.n}} account reconciliations."
    orch, _, resp, *_ = make_orch(kb, *simple(wrong, writer("There are {{r1.1.n}}.")), number_placeholders_enabled=True)
    assert (await orch.answer(Q, ALL)).answer == "There are 97."
    assert "{{r1.7.n}}" in resp.calls[1]["messages"][0].text
    orch, *_ = make_orch(kb, *simple(wrong, writer(wrong)), number_placeholders_enabled=True)
    env = await orch.answer(Q, ALL)
    assert "{{" not in env.answer and "not available" in env.answer and any("could not be checked" in n for n in env.notices)


def two_results(ids, *more):
    """The agent runs two queries (97 and 41) and cites `ids`."""
    def respond(sql):
        return ([("n", "LONG")], [[41]]) if "period_dimensions" in sql.lower() else data_responder(sql)
    script = [fake.tool_calls([route("complex")]), fake.tool_call("run_sql", {"sql": COUNT_SQL}),
              fake.tool_call("run_sql", {"sql": f"SELECT COUNT(*) AS n FROM {PERIODS}"}),
              fake.tool_call("submit_result", {"status": "answered", "answer": "There are 97 and 41.", "result_ids": ids}), *more]
    return script, FakeMcpServer(respond)


async def test_only_numbers_of_cited_results_count(kb):
    fixed = fake.tool_call("submit_result", {"status": "answered", "answer": "There are 97 and 41.", "result_ids": ["r1", "r2"]})
    script, server = two_results(["r1"], fixed)
    orch, sql_p, *_ = make_orch(kb, script, [writer("There are 97 and 41.")], server, deep_analysis=True, cited_numbers_enforce_enabled=True)
    env = await orch.answer("Compare them", ALL)
    assert "not in result_ids: 41" in str(sql_p.calls[4]["messages"][-1]) and not env.debug.unsupported_numbers
    # the writer is held to the same rule
    script, server = two_results(["r1"], fixed.model_copy(deep=True))
    script[3:] = [fake.tool_call("submit_result", {"status": "answered", "answer": "There are 97.", "result_ids": ["r1"]})]
    orch, *_ = make_orch(kb, script, [writer("97 and 41."), writer("97 and 41.")], server, deep_analysis=True, cited_numbers_enforce_enabled=True)
    assert (await orch.answer("Compare them", ALL)).debug.unsupported_numbers == ["41"]
    # off: any result of the question counts
    script, server = two_results(["r1"])
    orch, *_ = make_orch(kb, script, [writer("There are 97 and 41.")], server, deep_analysis=True)
    assert not (await orch.answer("Compare them", ALL)).debug.unsupported_numbers


async def test_the_supervisor_must_cite_too(kb):
    done = {"status": "answered", "answer": "There are 97.", "how_calculated": "Counted."}
    script = [fake.tool_calls([route("complex"), ("ask_sql_agent", {"task": "count"})]), fake.tool_call("run_sql", {"sql": COUNT_SQL}),
              fake.tool_call("submit_result", {"answer": "97", "status": "ok", "result_ids": ["r1"], "explanation": "Counted."}),
              fake.tool_call("submit_result", done), fake.tool_call("submit_result", {**done, "result_ids": ["r1"]})]
    orch, sql_p, *_ = make_orch(kb, script, [writer("There are 97.")], cited_numbers_enforce_enabled=True)
    env = await orch.answer("Compare them", ALL)
    assert env.status == "answered" and len(sql_p.calls) == 5


# ---------------------------------------------------------------------------------------------------- gaps


def test_gaps_are_read_safely():
    d = SupervisorDraft.from_data({"status": "answered", "answer": "x", "gaps": [
        {"kind": "no_rows", "what": "the budget of 2025."}, {"kind": "odd", "what": "y"}, {"kind": "no_rows"}, "text"]}, "", False)
    assert [(g.kind, g.what) for g in d.gaps] == [("no_rows", "the budget of 2025."), ("failed", "y")]
    assert gap_caveats(d.gaps)[0] == "No data was found for the budget of 2025."
    assert SupervisorDraft.from_data({"answer": "x", "gaps": "none"}, "", False).gaps == []
    assert gap_caveats([Gap(what="z")] * 2) == ["This could not be worked out: z."]


@pytest.mark.parametrize("settings, status", [({}, "answered"), ({"typed_gaps_enabled": True}, "answered"), ({"gap_check_enabled": True}, "partial")])
async def test_a_reported_gap_makes_the_answer_partial(kb, settings, status):
    script = [fake.tool_calls([route("complex")]), fake.tool_call("run_sql", {"sql": COUNT_SQL}),
              fake.tool_call("submit_result", {"status": "answered", "answer": "There are 97.", "result_ids": ["r1"],
                                               "gaps": [{"kind": "no_rows", "what": "the budget for 2025"}]})]
    orch, *_ = make_orch(kb, script, [writer("There are 97.")], deep_analysis=True, **settings)
    env = await orch.answer("Compare with the budget", ALL)
    assert env.status == status and (("No data was found for the budget for 2025." in env.notices) is (status == "partial"))
    for agent in (orch.supervisor, orch.sql_agent, orch.analyst_agent, orch.deep_agent):
        assert ("gaps" in agent.finish_tool.input_schema["properties"]) is bool(settings)
        assert ("## What is missing" in agent.system_prompt) is bool(settings)


# ---------------------------------------------------------------------------------------------------- contradictions and trust


def result(rows, table, columns=("ENTITY", "total"), where="ENTITY = 'UK07'", rid="r1"):
    return SqlResult(result_id=rid, columns=list(columns), rows=rows, row_count=len(rows), tables=[table],
                     sql=f"SELECT ENTITY, SUM(x) AS total FROM {table} WHERE {where} GROUP BY ENTITY")


@pytest.mark.parametrize("other, found", [
    (dict(rows=[["UK07", 90.0]], table=OTHER_AREA), True),
    (dict(rows=[["UK07", 100.0]], table=OTHER_AREA), False),  # they agree
    (dict(rows=[["UK03", 90.0]], table=OTHER_AREA), False),  # about something else
    (dict(rows=[["UK07", 90.0]], table=FACTS), False),  # the same source asked twice
    (dict(rows=[["UK07", 90.0]], table=OTHER_AREA, where="ENTITY = 'UK07' AND y = 2025"), False),  # other filters
    (dict(rows=[["UK07", 90.0]], table=OTHER_AREA, columns=("ENTITY", "budget")), False),  # other figures
    (dict(rows=[["UK07", 90.0], ["UK07", 80.0]], table=OTHER_AREA), False),  # not one figure per entity
])
def test_two_sources_that_contradict_each_other(kb, other, found):
    notes = disagreements([result([["UK07", 100.0]], FACTS), result(**other, rid="r2")], kb)
    assert bool(notes) is found
    if found:
        assert "100 and 90" in notes[0] and "silver" not in notes[0] and "Fynapse subledger journals" in notes[0]


def test_the_pattern_of_a_query_ignores_only_the_entity_the_period_and_the_layout(kb):
    def p(where, select="COUNT(*) AS n", alias="f", tail=""):
        return query_pattern(f"SELECT {select} FROM {OTHER_AREA} {alias} WHERE {where}{tail}", kb, 1000)

    page = kb.resolve_table(OTHER_AREA)
    ent, per = page.meta.entity_column, page.meta.period_columns[0]
    base = p(f"f.{ent} = 'UK07' AND f.{per} = 2025 AND f.STATUS = 'Posted'")
    assert base and base == p(f"j.STATUS = 'Posted' AND j.{per} = 2026 AND j.{ent.lower()} = 'UK03'", "count(*) AS total", "j", " LIMIT 1000")
    assert base != p(f"f.{ent} = 'UK07' AND f.{per} = 2025 AND f.STATUS = 'Draft'")
    assert base != p(f"f.{ent} = 'UK07' AND f.{per} = 2025")
    assert base != p(f"f.{ent} = 'UK07' AND f.{per} = 2025 AND f.STATUS = 'Posted'", tail=" LIMIT 5")
    assert query_pattern(f"SELECT 1 FROM {FACTS} a JOIN {FACTS} b ON a.x = b.x", kb, 1000) == ""  # cannot be told safely
    r = SqlResult(sql=f"SELECT COUNT(*) FROM {OTHER_AREA} WHERE {ent} = 'X' AND {per} = 1 AND STATUS = 'Posted'")
    assert trust_label([r], {base.replace("f.", "")}, kb, 1000, doubts=True) == "unverified"
    assert trust_label([r], set(), kb, 1000, doubts=False) == "checked"
    assert trust_label([r], {query_pattern(r.sql, kb, 1000)}, kb, 1000, doubts=False) == "verified_pattern"


async def test_the_label_is_shown_stored_and_kept_with_a_repeated_answer(kb):
    sql, written = simple()
    orch, *_ = make_orch(kb, [*sql, fake.tool_calls([route("simple_data")])], written, trust_label_enabled=True)
    env = await orch.answer(Q, ALL)
    again = await orch.answer(Q, ALL)
    assert env.trust_label == again.trust_label == "checked" and again.debug.cache_hit
    assert to_ui_body(env, query=Q, user_id="u", session_id=None)["trust_label"] == "checked"
    row = final_message_row(env, user_id="u", turn_index=1, question=Q, created_at=utcnow(), completed_at=utcnow())
    assert row["trust_label"] == "checked"
    orch, *_ = make_orch(kb, *simple("There are 98.", writer("There are 99.")), trust_label_enabled=True)
    assert (await orch.answer(Q, ALL)).trust_label == "unverified"
    orch, *_ = make_orch(kb, *simple())
    assert (await orch.answer(Q, ALL)).trust_label == ""


# ---------------------------------------------------------------------------------------------------- data as of


class Tables:
    def __init__(self, dates):
        self.dates, self.asked = dates, []

    async def query(self, sql, timeout_s=None):
        self.asked.append(sql)
        value = self.dates[sql.split(".")[-1]]
        if isinstance(value, Exception):
            raise value
        return SimpleNamespace(columns=[SimpleNamespace(name="format"), SimpleNamespace(name="lastModified")], rows=[["delta", value]])


async def test_the_oldest_table_gives_the_date_and_a_missing_one_gives_none(kb):
    client = Tables({"adra_account_facts": "2026-12-20T03:00:00Z", "adra_period_dimensions": dt.datetime(2026, 12, 1, 5), "fact_fynapse_slr_journals": ValueError("no")})
    f = Freshness(client, kb, 600)
    assert await f.as_of([FACTS, PERIODS]) == dt.date(2026, 12, 1)
    assert await f.as_of([FACTS]) == dt.date(2026, 12, 20) and len(client.asked) == 2  # kept for a while
    assert await f.as_of([FACTS, OTHER_AREA]) is None and await f.as_of([]) is None
    assert await f.as_of(["x; DROP TABLE y"]) is None and len(client.asked) == 3


async def test_a_slow_lookup_never_holds_the_answer_back(kb):
    import asyncio

    gate = asyncio.Event()

    class Slow(Tables):
        async def query(self, sql, timeout_s=None):
            await gate.wait()
            return await super().query(sql)

    f = Freshness(Slow({"adra_account_facts": "2026-12-20"}), kb, 600, wait_s=0.01)
    assert await f.as_of([FACTS]) is None
    gate.set()
    await asyncio.sleep(0.01)
    assert await f.as_of([FACTS]) == dt.date(2026, 12, 20)


async def test_the_answer_says_how_old_its_data_is(kb):
    def respond(sql):
        if sql.startswith("DESCRIBE DETAIL"):
            return [("lastModified", "TIMESTAMP")], [["2026-12-20T03:00:00.000Z"]]
        return data_responder(sql)

    orch, *_ = make_orch(kb, *simple(), FakeMcpServer(respond), data_as_of_enabled=True)
    env = await orch.answer(Q, ALL)
    assert env.data_as_of == "2026-12-20" and "Data as of 20 Dec 2026." in env.notices
    assert to_ui_body(env, query=Q, user_id="u", session_id=None)["data_as_of"] == "2026-12-20"
