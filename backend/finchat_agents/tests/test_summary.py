"""Task 09: summary agent with fakes: config SQL validity, ranking, flagging, card text number check, the 2-query
investigator budget, dry run, storage (run row, cards, supersede, missing tables) and GET /v3/cards role filtering."""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
from decimal import Decimal

import httpx
import pytest
from fastapi import FastAPI

from text2sql_kit.access import AccessConfig, Role, UserAccess
from finchat_agents.agents.specialists import build_sql_agent
from finchat_agents.api.router import create_router
from finchat_agents.config import Settings
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm import fake
from text2sql_kit.llm.fake import FakeProvider
from text2sql_kit.llm.types import LLMResult, ModelHandle, ToolCall
from text2sql_kit.runtime.tools import RunContext
from finchat_agents.storage.aiops import AiopsStore
from finchat_agents.storage.summary_store import SummaryStore, SummaryTablesMissing, build_supersede
from finchat_agents.summary.cards import NO_CAUSE, CardWriter, investigate, plain_card
from finchat_agents.summary.facts import Fact, Part, Reason, collect_facts, load_config, rank_and_select, reasons_text, render, sql_literal
from finchat_agents.summary.pipeline import cards_markdown, run_summary
from text2sql_kit.tools import build_data_tools
from text2sql_kit.tools.sql_guard import guard_sql
from text2sql_kit.tracing import MemorySink, Tracer

from .fakes import DT, L, S, FakeMcpServer, data_responder, make_deps

SERVICE = UserAccess(user_id="service", role=Role(name="finance_all", domains=["*"]))
CFG = load_config(Settings(_env_file=None).summary_metrics_path)
D = "DECIMAL"


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


TODAY = dt.date(2026, 11, 20)
MONTHS = [("month_start", DT), ("label", S), ("sort_key", DT), ("period_end", DT)]


def summary_responder(sql: str):
    s = " ".join(sql.lower().split())
    if "as scope" in s and "period_name" in s:
        return [("scope", S), ("label", S), ("sort_key", DT), ("period_end", DT)], [
            [who, label, end, end] for who, label, end in (
                ("Cars USA Shipping, LLC", "Nov 26", "2026-11-30"), ("Cars USA Shipping, LLC", "Oct 26", "2026-10-31"),
                ("Cars USA Shipping, LLC", "Sep 26", "2026-09-30"), ("100-Northwind", "Feb 25", "2025-02-28"))]
    if "as scope" in s:  # fixed assets: no months with data
        return [("scope", S), *MONTHS], []
    if "last_day" in s:
        return MONTHS, [["2026-09-01", "Sep 26", "2026-09-01", "2026-09-30"], ["2026-08-01", "Aug 26", "2026-08-01", "2026-08-31"]]
    if "as previous" in s:
        if "account_type" in s:
            return [("grp", S), ("value", L), ("previous", L)], [["Bank", 9, 5], ["Clearing", 3, 1], ["Payroll", 5, 6]]
        if "parent_entity" in s:
            return [("grp", S), ("value", D), ("previous", D)], [["E1", "9000", "4000"], ["E2", "1000", "1000"]]
        return [("grp", S), ("value", L), ("previous", L)], []
    label = next((x for x in ("oct 26", "sep 26", "feb 25") if f"'{x}'" in s), None)
    if "is_finalized" in s:
        return [("value", L)], [[{"oct 26": 17, "sep 26": 12, "feb 25": 38}[label]]]
    if "unidentified_balance_abs" in s:
        return [("value", D)], [[{"oct 26": "22831252.26", "sep 26": "22000000.00", "feb 25": "3940448.00"}[label]]]
    if "account_status" in s and "grp" in s:
        return [("grp", S), ("value", L)], [["Approved", 6], ["Not prepared", 11], ["Prepared", 6]]
    if "count(*)" in s and "source_system" in s:
        return [("grp", S), ("value", L)], ([["NOVIDEA", 433], ["ACCRUAL", 100]] if "2026-09-01" in s else [["NOVIDEA", 200], ["ACCRUAL", 100]])
    if "sum(abs(reporting_amount))" in s:
        return [("grp", S), ("value", D)], ([["Premium", "10000"], ["Claim", "500"]] if "2026-09-01" in s else [["Premium", "5000"], ["Claim", "500"]])
    return data_responder(sql)


# ---------------------------------------------------------------- config

def test_every_metric_and_period_sql_passes_the_guardrails(kb):
    sample = {"scope": "Cars USA Shipping, LLC", "label": "Oct 26", "prev_label": "Sep 26", "month_start": "2026-09-01",
              "prev_month_start": "2026-08-01", "grp": "Approved"}
    for name, ps in CFG.period_sets.items():
        guard_sql(ps["sql"], kb, SERVICE, 1000)
    for m in CFG.metrics:
        assert m.drivers and m.unit
        for sql in (m.sql, *(d.sql for d in m.drivers)):
            g = guard_sql(render(sql, sample), kb, SERVICE, 1000, columns=True, source_rules=True)
            assert {p.id for p in g.tables} <= set(m.tables) | {"silver.adra_account_dimensions"}
            assert all(p.meta.layer == "silver" for p in g.tables)  # production has no gold
    assert set(CFG.domains) == {"recon", "subledger", "fa"} and CFG.defaults.top_n == 5


def test_literals_are_quoted_safely():
    assert sql_literal("O'Brien'; DROP TABLE x --") == "'O''Brien''; DROP TABLE x --'"
    assert sql_literal(9) == "9" and sql_literal(None) == "NULL"
    with pytest.raises(KeyError, match="placeholder"):
        render("SELECT {missing}", {"label": "x"})


# ---------------------------------------------------------------- facts, ranking, flagging

async def test_collect_rank_and_flag(kb):
    deps, server = make_deps(FakeMcpServer(summary_responder), kb=kb)
    errors: list[str] = []
    facts = await collect_facts(CFG, deps, SERVICE, ["recon", "subledger"], errors, TODAY)
    assert errors == []
    by = {(f.metric_id, f.scope, f.group): f for f in facts}
    nf = by[("recon_not_finalized", "Cars USA Shipping, LLC", None)]
    assert (nf.current_value, nf.previous_value, nf.change_abs, nf.change_pct) == (17, 12, 5, Decimal("41.7"))
    assert nf.period_label == "Oct 26" and nf.comparison_label == "vs Sep 26"
    assert by[("recon_not_finalized", "100-Northwind", None)].previous_value is None  # only one period
    selected = rank_and_select(facts, CFG)
    recon = [f for f in selected if f.domain == "recon"]
    assert recon[0] is nf and nf.flagged and nf.card_type == "key_change" and nf.rank == 1
    unid = by[("recon_unidentified_abs", "Cars USA Shipping, LLC", None)]
    assert not unid.selected  # +3.8%: below the 10% threshold
    assert nf.assessment == "worse"  # more open work
    assert all(f.card_type == "status" for f in recon[1:])  # the rest are Northwind status facts
    assert len(recon) == 4  # its three approval statuses are one card
    statuses = next(f for f in recon if f.metric_id == "recon_status_counts")
    assert statuses.group == "Not prepared" and [p.name for p in statuses.parts] == ["Approved", "Prepared"]
    src = by[("subledger_lines_by_source", None, "NOVIDEA")]
    assert src.flagged and src.change_pct == Decimal("116.5")
    premium = by[("subledger_gross_by_event", None, "Premium")]
    assert premium.selected and not premium.assessment and not by[("subledger_gross_by_event", None, "Claim")].selected  # no change


async def test_a_period_set_without_rows_is_an_error_not_a_silent_empty_domain(kb):
    def responder(sql: str):
        if "last_day" in sql.lower():
            return MONTHS, []
        return summary_responder(sql)

    deps, _ = make_deps(FakeMcpServer(responder), kb=kb)
    errors: list[str] = []
    facts = await collect_facts(CFG, deps, SERVICE, ["subledger"], errors)
    assert facts == [] and len(errors) == 2 and all("no periods with data" in e for e in errors)


async def test_a_null_value_makes_no_card_and_the_subledger_months_skip_empty_dates(kb):
    """A SUM over no rows is NULL: that must not become a "not available" card; and lines without a date are not
    offered as a period."""
    def responder(sql: str):
        if "sum(abs(reporting_amount))" in sql.lower():
            return [("grp", S), ("value", D)], [["Premium", None]]
        return summary_responder(sql)

    deps, _ = make_deps(FakeMcpServer(responder), kb=kb)
    errors: list[str] = []
    facts = await collect_facts(CFG, deps, SERVICE, ["subledger"], errors)
    assert errors == [] and not [f for f in facts if f.metric_id == "subledger_gross_by_event"]
    assert [f for f in facts if f.metric_id == "subledger_lines_by_source"]  # the other metric still produces facts
    assert "CORE_DATE IS NOT NULL" in CFG.period_sets["slr_months"]["sql"]


def fact(mid, cur, prev, pct=None, domain="recon", scope=None, group=None):
    f = Fact(metric_id=mid, domain=domain, metric_name=group or mid, scope=scope, group=group, current_value=Decimal(cur),
             previous_value=Decimal(prev), comparison_label="vs Sep 26", period_label="Oct 26")
    f.change_abs = f.current_value - f.previous_value
    f.change_pct = Decimal(str(pct)) if pct is not None else None
    return f


def test_new_from_zero_values_do_not_push_out_a_real_big_decline():
    """Fixed assets once showed five "new from zero" cards and dropped a -97% fall (182 -> 5) because zero-previous sorted first."""
    new = [fact("fa_amount_by_type", 9000, 0, domain="fa", group=f"type {i}") for i in range(6)]
    decline = fact("fa_amount_by_type", 5000, 182000, -97.3, domain="fa", group="Depreciation")
    sel = rank_and_select([*new, decline], CFG)
    assert sel == [decline] and decline.flagged and len(decline.parts) == 4  # one story, one card


def test_ranking_weighs_the_amount_and_the_percentage():
    small = fact("recon_not_finalized", 5, 2, 150)
    large = fact("recon_unidentified_abs", 30_000_000, 25_000_000, 20)
    new = fact("recon_status_counts", 5, 0)
    below = [fact("recon_not_finalized", 13, 12, 8.3), fact("recon_unidentified_abs", 1010, 900, 12.2)]
    sel = rank_and_select([small, *below, new, large], CFG)
    assert sel == [new, large, small]  # 20% of millions before 2 to 5 items
    assert small.flagged and not large.flagged and not new.flagged and not any(f.selected for f in below)


def test_one_company_does_not_fill_the_list():
    a = [fact("recon_not_finalized", 90 - i, 10, 200, scope="A") for i in range(6)]
    b = fact("recon_not_finalized", 14, 10, 40, scope="B")
    sel = rank_and_select([*a, b], CFG)
    assert b in sel and len(sel) == 5 and [f.rank for f in sel] == [1, 2, 3, 4, 5]
    assert len(rank_and_select([fact("recon_not_finalized", 90 - i, 10, 200, scope="A") for i in range(6)], CFG)) == 5  # nobody else


async def test_an_unfinished_period_is_not_compared(kb):
    def only_november(sql: str):
        cols, rows = summary_responder(sql)
        return (cols, rows[:1]) if "as scope" in sql.lower() else (cols, rows)

    deps, _ = make_deps(FakeMcpServer(lambda q: ([("value", L)], [[4]]) if "is_finalized" in q.lower() else only_november(q)), kb=kb)
    cfg = CFG.model_copy(update={"metrics": CFG.metrics[:1]})
    f, = await collect_facts(cfg, deps, SERVICE, ["recon"], [], TODAY)  # November ends on the 30th
    assert f.unfinished and f.period_label == "Nov 26 (not finished)" and f.change_abs is None
    done, = await collect_facts(cfg, deps, SERVICE, ["recon"], [], dt.date(2026, 12, 1))
    assert not done.unfinished and done.period_label == "Nov 26"


# ---------------------------------------------------------------- reasons

def moved(change, *parts, by="account"):
    f = fact("m", 1000 + change, 1000, 10)
    f.reasons = [Reason(by=by, parts=[Part(name=n, current_value=Decimal(c), previous_value=Decimal(p)) for n, c, p in parts])]
    return reasons_text(f)


def test_reasons_are_written_by_code():
    assert moved(100, ("A", 90, 10), ("B", 30, 5), ("C", 5, 10)) == "By account: A (up 80), B (up 25)."  # 105%: no share
    assert moved(100, ("A", 90, 10), ("B", 12, 5)) == "By account: A (up 80), B (up 7), together 87% of the change."
    assert moved(100, ("A", 150, 10), ("B", 10, 50)) == "By account: A (up 140). Partly offset by B (down 40)."
    assert moved(-1000, ("A", 0, 50), ("B", 0, 40)).startswith("Spread over many; the largest by account: A (down 50)")
    assert moved(100, ("B", 10, 50)) == "" and moved(100) == ""


async def test_a_reason_that_cannot_be_read_does_not_cost_the_card(kb):
    def broken(sql: str):
        if "as previous" in sql.lower():
            raise ValueError("[SOME_ERROR] no")
        return summary_responder(sql)

    result, _ = await run(kb, responder=broken)
    assert result.status == "succeeded" and result.warnings and "reason by" in cards_markdown(result).lower()


# ---------------------------------------------------------------- overview

async def overview(reply, cards):
    writer = CardWriter(ModelHandle(FakeProvider([reply]), "gptoss"))
    return await writer.overview("Reconciliation", cards, RunContext(tracer=Tracer([MemorySink()])))


async def test_the_overview_uses_only_figures_of_the_cards():
    f = fact("recon_not_finalized", 17, 12, 41.7)
    f.card_type = "key_change"
    cards = [(f, plain_card(f))]
    good = "Open reconciliations rose from 12 to 17."
    assert await overview(fake.tool_call("submit_result", {"overview": good}), cards) == good
    text = await overview(fake.tool_call("submit_result", {"overview": "They rose by 99."}), cards)
    assert "99" not in text and text.startswith("1 change stands out.")
    f.card_type = "status"
    assert "No change in this area" in await overview(fake.tool_call("submit_result", {"overview": "x"}), cards)


# ---------------------------------------------------------------- card text

async def test_card_writer_number_check_falls_back_to_plain_text():
    f1 = Fact(metric_id="m", domain="recon", metric_name="Not finalized", period_label="Oct 26", comparison_label="vs Sep 26",
              current_value=Decimal(17), previous_value=Decimal(12), change_abs=Decimal(5), change_pct=Decimal("41.7"))
    f2 = f1.model_copy(update={"fact_id": "f2"})

    def reply(record):
        return fake.tool_call("submit_result", {"cards": [
            {"fact_id": f1.fact_id, "title": "Not finalized up 41.7%", "card_text": "17 in Oct 26, up from 12 in Sep 26."},
            {"fact_id": "f2", "title": "Big jump", "card_text": "Up to 99 accounts."}]})

    writer = CardWriter(ModelHandle(FakeProvider([reply]), "gptoss"))
    out = await writer.write([f1, f2], RunContext(tracer=Tracer([MemorySink()])))
    assert out[f1.fact_id].card_text == "17 in Oct 26, up from 12 in Sep 26." and not out[f1.fact_id].fallback
    assert out["f2"].fallback and out["f2"].card_text == plain_card(f2).card_text
    assert "compared with 12 in Sep 26 (+41.7%)" in out["f2"].card_text


# ---------------------------------------------------------------- investigator budget

async def test_investigator_has_a_two_query_budget(kb):
    deps, server = make_deps(FakeMcpServer(summary_responder), kb=kb)
    q = "SELECT COUNT(*) AS n FROM lakehouse_mvpai.silver.adra_account_facts"
    p = FakeProvider([fake.tool_call("run_sql", {"sql": q}), fake.tool_call("run_sql", {"sql": q}),
                      fake.tool_call("run_sql", {"sql": q}),
                      fake.tool_call("submit_result", {"answer": "Mostly new accounts.", "status": "ok", "result_ids": ["r1"], "explanation": "e"})])
    agent = build_sql_agent(ModelHandle(p, "claude"), build_data_tools(deps), kb)
    f = Fact(metric_id="m", domain="recon", metric_name="Not finalized", current_value=Decimal(17), previous_value=Decimal(12),
             change_abs=Decimal(5), change_pct=Decimal("41.7"), period_label="Oct 26", comparison_label="vs Sep 26")
    inv = await investigate(agent, f, SERVICE, Tracer([MemorySink()]))
    assert len(server.queries) == 2 and len(inv.sql) == 2
    third = p.calls[3]["messages"][-1].content[0]
    assert third.is_error and "SQL call budget reached (2 queries" in third.content
    assert inv.status == "explained" and inv.explanation == "Mostly new accounts."
    assert "at most 2 queries" in p.calls[0]["messages"][0].text


async def test_investigator_no_cause(kb):
    deps, _ = make_deps(FakeMcpServer(summary_responder), kb=kb)
    p = FakeProvider([fake.tool_call("submit_result", {"answer": "", "status": "no_data", "result_ids": [], "explanation": ""})])
    inv = await investigate(build_sql_agent(ModelHandle(p, "c"), build_data_tools(deps), kb), Fact(metric_id="m", domain="recon",
                            metric_name="x"), SERVICE, Tracer([MemorySink()]))
    assert inv.status == "no_cause_found" and inv.explanation == NO_CAUSE


# ---------------------------------------------------------------- pipeline

def card_reply(record):
    if record["messages"][0].text.startswith("Area:"):
        return fake.tool_call("submit_result", {"overview": ""})
    facts = json.loads(record["messages"][0].text.split("\n", 1)[1])
    cards = [{"fact_id": f["fact_id"], "title": f["name"][:40], "card_text": f"{f['name']} in {f['period']}."} for f in facts]
    return LLMResult(tool_calls=[ToolCall(id="w1", name="submit_result", input={"cards": cards})], stop_reason="tool_use")


def investigator_script():
    return [fake.tool_call("submit_result", {"answer": "Driven by accounts moving back to not prepared.", "status": "ok",
                                             "result_ids": [], "explanation": "e"}),
            fake.tool_call("submit_result", {"answer": "", "status": "no_data", "result_ids": [], "explanation": ""})]


async def run(kb, store=None, dry_run=True, domains=("recon", "subledger"), responder=summary_responder):
    deps, server = make_deps(FakeMcpServer(responder), kb=kb)
    sql_agent = build_sql_agent(ModelHandle(FakeProvider(investigator_script()), "claude"), build_data_tools(deps), kb)
    writer = CardWriter(ModelHandle(FakeProvider([card_reply] * 6), "gptoss"))  # an overview that is no overview: plain text
    return await run_summary(cfg=CFG, deps=deps, sql_agent=sql_agent, card_writer=writer, access=SERVICE, store=store,
                             domains=list(domains), dry_run=dry_run, today=TODAY), server


async def test_dry_run_produces_cards_and_explanations_without_writing(kb):
    result, server = await run(kb)
    assert result.status == "succeeded" and result.dry_run
    domains = {c["domain"] for c in result.cards}
    assert domains == {"recon", "subledger"}
    top = [c for c in result.cards if c["card_type"] == "highlight"]
    assert [(c["domain"], c["rank"]) for c in top] == [("recon", 0), ("subledger", 0)] and all(c["card_text"] for c in top)
    by = {c["metric_name"]: c for c in result.cards}
    open_ = by["Reconciliations not finalized (Cars USA Shipping, LLC)"]
    # the three contributors sum to the change of 5: +4, +2 and -1
    assert open_["explanation"] == "By account type: Bank (up 4), Clearing (up 2). Partly offset by Payroll (down 1)."
    assert open_["explanation_status"] == "explained" and open_["investigator_sql"] is None  # no model was needed
    assert "E1 (up 5,000), together 100% of the change" in by["Gross amount posted by business event: Premium"]["explanation"]
    lines = by["Journal lines by source system: NOVIDEA"]  # big, and its reason query found nothing: the investigator looks
    assert lines["is_flagged"] and lines["explanation_status"] == "explained" and "not prepared" in lines["explanation"]
    assert not any(q.lower().startswith(("merge", "update", "insert")) for q in server.queries)
    md = cards_markdown(result)
    assert "dry run" in md and "[flagged]" in md


class SummaryExecutor:
    def __init__(self, missing: bool = False, cards: list[dict] | None = None, fail_domain: str | None = None):
        self.missing, self.cards, self.fail_domain = missing, cards or [], fail_domain
        self.statements: list[tuple[str, dict]] = []
        self.batches: list[list[tuple[str, dict]]] = []
        self.queries: list[tuple[str, dict]] = []

    async def execute(self, statements):
        if self.fail_domain and any(p.get("domain") == self.fail_domain for sql, p in statements if "summary_cards" in sql):
            raise RuntimeError("warehouse unavailable")
        self.batches.append(list(statements))
        self.statements += statements

    async def query(self, sql, params):
        self.queries.append((sql, params))
        if sql.startswith("SELECT 1 FROM") and self.missing:
            raise RuntimeError("[TABLE_OR_VIEW_NOT_FOUND] The table or view `lakehouse_mvpai`.`aiops`.`finance_chat_summary_runs` cannot be found.")
        if "finance_chat_summary_cards" in sql:
            return self.cards
        return []


async def test_real_run_writes_run_row_cards_and_supersedes(kb):
    ex = SummaryExecutor()
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False)
    runs = [s for s in ex.statements if "MERGE INTO lakehouse_mvpai.aiops.finance_chat_summary_runs " in s[0]]
    assert [s[1]["r0_status"] for s in runs] == ["running", "succeeded"]
    final = runs[-1][1]
    assert final["r0_cards_created"] == len(result.cards) and final["r0_cards_flagged"] == 3 and final["r0_run_id"] == result.run_id
    cards = [s for s in ex.statements if "MERGE INTO lakehouse_mvpai.aiops.finance_chat_summary_cards " in s[0]]
    assert len(cards) == 2 and sum(c[0].count(" UNION ALL ") + 1 for c in cards) == len(result.cards)  # one MERGE per domain
    supersede = [s for s in ex.statements if s[0].startswith("UPDATE lakehouse_mvpai.aiops.finance_chat_summary_cards")]
    assert {s[1]["domain"] for s in supersede} == {"recon", "subledger"}
    assert all(s[1]["run_id"] == result.run_id and "run_id <> CAST(:run_id AS STRING)" in s[0] for s in supersede)
    events = [s for s in ex.statements if "finance_chat_message_events" in s[0]]
    assert events and events[0][1]["r0_message_id"] == result.run_id  # trace events keyed by the run id
    assert not any("CREATE" in s[0].upper().split("(")[0] for s in ex.statements)  # never creates tables


async def test_missing_tables_stop_with_a_clear_message_and_write_nothing(kb):
    ex = SummaryExecutor(missing=True)
    with pytest.raises(SummaryTablesMissing, match="summary_tables.sql.*never creates tables"):
        await run(kb, store=SummaryStore(ex), dry_run=False)
    assert ex.statements == []


async def test_a_run_that_is_cut_off_is_marked_failed_and_keeps_the_older_cards(kb):
    """The app stops in the middle of a scheduled run."""
    ex = SummaryExecutor()

    def cut_off(sql):
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await run(kb, store=SummaryStore(ex), dry_run=False, responder=cut_off)
    row = final_run_row(ex)
    assert row["r0_status"] == "failed" and "stopped before it was finished" in row["r0_error_message"]
    assert not any("summary_cards" in s[0] for s in ex.statements)


def test_supersede_statement_covers_the_whole_domain():
    sql, params = build_supersede("lakehouse_mvpai", "aiops", "recon", "run-2")
    assert sql == ("UPDATE lakehouse_mvpai.aiops.finance_chat_summary_cards SET status = 'superseded' WHERE status = 'active' "
                   "AND domain = CAST(:domain AS STRING) AND run_id <> CAST(:run_id AS STRING)")
    assert params == {"domain": "recon", "run_id": "run-2"} and "metric_name" not in sql
    with pytest.raises(Exception):
        build_supersede("lakehouse_mvpai", "gold", "recon", "r")


# ---------------------------------------------------------------- supersede rules: success, partial failure, one domain

def card_batches(ex: SummaryExecutor) -> dict[str, list[str]]:
    """domain -> statement kinds ("MERGE" / "UPDATE") of its card batch."""
    out: dict[str, list[str]] = {}
    for batch in ex.batches:
        if not any("finance_chat_summary_cards" in sql for sql, _ in batch):
            continue
        upd = [p for sql, p in batch if sql.startswith("UPDATE")]
        assert len(upd) == 1 and batch[-1][0].startswith("UPDATE")  # supersede runs last, after the MERGE
        out[upd[0]["domain"]] = [sql.split()[0] for sql, _ in batch]
    return out


def final_run_row(ex: SummaryExecutor) -> dict:
    runs = [s[1] for s in ex.statements if "MERGE INTO lakehouse_mvpai.aiops.finance_chat_summary_runs " in s[0]]
    return runs[-1]


def never_deletes(ex: SummaryExecutor) -> bool:
    return not any(sql.lstrip().upper().startswith(("DELETE", "TRUNCATE", "DROP")) for sql, _ in ex.statements)


def card_domains_written(ex: SummaryExecutor) -> set[str]:
    """Domains of every card row MERGEd or superseded (MERGE params are r<i>_domain)."""
    out = set()
    for sql, p in ex.statements:
        if "finance_chat_summary_cards" in sql:
            out |= {v for k, v in p.items() if k == "domain" or k.endswith("_domain")}
    return out


async def test_successful_domains_supersede_all_their_older_cards(kb):
    ex = SummaryExecutor()
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False, domains=("recon", "subledger"))
    assert result.status == "succeeded" and result.domains == {"recon": "complete", "subledger": "complete"}
    batches = card_batches(ex)
    assert batches["recon"] == ["MERGE", "UPDATE"] and batches["subledger"] == ["MERGE", "UPDATE"]
    for sql, p in ex.statements:
        if sql.startswith("UPDATE"):
            assert "metric_name" not in sql and p["run_id"] == result.run_id  # whole domain, never this run's cards
    row = final_run_row(ex)
    assert row["r0_status"] == "succeeded" and row["r0_error_message"] is None
    assert never_deletes(ex)


async def test_a_domain_whose_data_has_no_periods_keeps_its_old_cards(kb):
    """fa has no months with data in this fake: an error, not a quiet empty domain that would replace its cards with nothing."""
    ex = SummaryExecutor()
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False, domains=("recon", "fa"))
    assert result.status == "partial" and result.domains == {"recon": "complete", "fa": "incomplete"}
    assert set(card_batches(ex)) == {"recon"} and card_domains_written(ex) == {"recon"}
    assert "fa: fa_amount_by_type: no periods with data" in final_run_row(ex)["r0_error_message"]


def failing_net_amount(sql: str):
    if "sum(abs(reporting_amount))" in sql.lower():
        raise ValueError("[UNRESOLVED_COLUMN.WITH_SUGGESTION] A column with name `REPORTING_AMOUNT` cannot be resolved.")
    return summary_responder(sql)


async def test_partly_processed_domain_keeps_its_previous_cards(kb):
    ex = SummaryExecutor()
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False, responder=failing_net_amount)
    # subledger: lines_by_source worked, gross_by_event failed -> partly processed -> nothing saved or superseded
    assert result.status == "partial" and result.domains == {"recon": "complete", "subledger": "incomplete"}
    assert set(card_batches(ex)) == {"recon"} and card_domains_written(ex) == {"recon"}
    assert result.held_cards and all(c["domain"] == "subledger" for c in result.held_cards)
    assert all(c["domain"] == "recon" for c in result.cards)
    row = final_run_row(ex)
    assert row["r0_status"] == "partial" and row["r0_error_message"].startswith("subledger: subledger_gross_by_event")
    assert "recon" not in row["r0_error_message"]  # only failed domains are listed
    assert row["r0_cards_created"] == len(result.cards)
    assert "Not saved" in cards_markdown(result) and never_deletes(ex)


async def test_failed_card_save_does_not_supersede_and_marks_partial(kb):
    ex = SummaryExecutor(fail_domain="recon")
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False)
    assert result.domains == {"recon": "incomplete", "subledger": "complete"} and result.status == "partial"
    assert set(card_batches(ex)) == {"subledger"}  # the recon MERGE + UPDATE batch never ran
    assert "recon: saving cards failed" in final_run_row(ex)["r0_error_message"]


async def test_all_domains_failed_is_failed_supersedes_nothing_and_summarises_errors(kb):
    long_msg = "[TABLE_OR_VIEW_NOT_FOUND] " + "x" * 500

    def broken(sql: str):
        if "as scope" in sql.lower() or "last_day" in sql.lower():
            raise ValueError(long_msg)
        return summary_responder(sql)

    ex = SummaryExecutor()
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False, responder=broken, domains=("recon", "subledger", "fa"))
    assert result.status == "failed" and result.domains == {"recon": "incomplete", "subledger": "incomplete", "fa": "incomplete"}
    assert result.cards == [] and card_batches(ex) == {}
    assert not any("finance_chat_summary_cards" in sql for sql, _ in ex.statements)  # no card MERGE, no supersede
    row = final_run_row(ex)
    assert row["r0_status"] == "failed" and row["r0_cards_created"] == 0
    msg = row["r0_error_message"]
    parts = msg.split("; ")
    assert [p.split(":")[0] for p in parts] == ["recon", "subledger", "fa"]  # one short line per domain
    assert parts[0].endswith("(+2 more)")  # recon has three metrics on the same failing period set
    assert all(len(p) <= 200 for p in parts) and "xxxxx" * 40 not in msg
    assert never_deletes(ex)


def test_error_summary():
    from finchat_agents.summary.pipeline import error_summary

    assert error_summary({}) is None and error_summary({"recon": []}) is None
    assert error_summary({"recon": ["a  b\nc", "d"], "fa": ["e"]}) == "recon: a b c (+1 more); fa: e"
    assert len(error_summary({"recon": ["y" * 999]})) == len("recon: ") + 160


async def test_single_domain_run_only_touches_that_domain(kb):
    ex = SummaryExecutor()
    result, server = await run(kb, store=SummaryStore(ex), dry_run=False, domains=("subledger",))
    assert result.status == "succeeded" and result.domains == {"subledger": "complete"}
    assert set(card_batches(ex)) == {"subledger"} and card_domains_written(ex) == {"subledger"}
    assert all(c["domain"] == "subledger" for c in result.cards)
    assert not any("adra_" in q.lower() for q in server.queries)  # recon data is not even read
    assert final_run_row(ex)["r0_domains_0"] == "subledger"


async def test_unknown_domain_is_incomplete_and_supersedes_nothing(kb):
    ex = SummaryExecutor()
    result, _ = await run(kb, store=SummaryStore(ex), dry_run=False, domains=("recn",))
    assert result.status == "failed" and result.domains == {"recn": "incomplete"} and card_batches(ex) == {}
    assert "no metrics configured" in result.errors[0]


async def test_dry_run_with_failures_writes_nothing(kb):
    result, server = await run(kb, store=None, dry_run=True, responder=failing_net_amount)
    assert result.status == "partial" and result.domains["subledger"] == "incomplete"
    assert not any(q.lower().lstrip().startswith(("merge", "update", "insert", "delete")) for q in server.queries)


# ---------------------------------------------------------------- GET /v3/cards

CARD_ROWS = [{"card_id": "1", "domain": "recon", "rank": 1, "title": "Recon", "current_value": Decimal("17")},
             {"card_id": "2", "domain": "subledger", "rank": 1, "title": "Fynapse", "current_value": Decimal("433")}]
ACCESS = AccessConfig({
    "domains": {"recon": "ADRA", "subledger": "Fynapse", "fa": "FA"},
    "roles": {"finance_all": {"domains": ["*"]}, "recon_reader": {"domains": ["recon"]}},
    "users": {"cfo": "finance_all", "recon-user": "recon_reader"},
})


def cards_client(ex) -> httpx.AsyncClient:
    from types import SimpleNamespace

    settings = Settings(_env_file=None, allow_request_identity=True)
    service = SimpleNamespace(access=ACCESS, store=AiopsStore(ex) if ex else None,
                              orchestrator=SimpleNamespace(settings=settings))
    app = FastAPI()
    app.include_router(create_router(service), prefix="/v3")
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def test_cards_are_filtered_by_role():
    ex = SummaryExecutor(cards=CARD_ROWS)
    async with cards_client(ex) as c:
        recon = (await c.get("/v3/cards", params={"user_id": "recon-user"})).json()["cards"]
        assert [x["card_id"] for x in recon] == ["1"]  # the subledger row is dropped in code even if the query returned it
        sql, params = ex.queries[-1]
        assert "domain IN (CAST(:d0 AS STRING))" in sql and params == {"d0": "recon"} and "investigator_sql" not in sql
        everything = (await c.get("/v3/cards", params={"user_id": "cfo"})).json()["cards"]
        assert {x["domain"] for x in everything} == {"recon", "subledger"} and "domain IN" not in ex.queries[-1][0]
        assert everything[0]["current_value"] == "17"
        assert (await c.get("/v3/cards", params={"user_id": "nobody"})).json() == {"cards": []}
        assert (await c.get("/v3/cards")).status_code == 401
    async with cards_client(None) as c:
        assert (await c.get("/v3/cards", params={"user_id": "cfo"})).status_code == 503
