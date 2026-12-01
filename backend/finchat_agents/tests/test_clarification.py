"""Clarification questions: which company (choices read from the data) and unclear requests. Fake models and a fake MCP
server only."""
from __future__ import annotations

import pytest

from finchat_agents.access.rbac import Role, UserAccess
from finchat_agents.agents.clarify import _area_tables, company_clarification
from finchat_agents.agents.fast_path import SUBMIT_SQL
from finchat_agents.agents.specialists import load_prompt
from finchat_agents.agents.supervisor import ROUTE_SPEC
from finchat_agents.knowledge.loader import Knowledge
from finchat_agents.llm import fake

from .fakes import FakeMcpServer, L, S, data_responder, make_deps
from .test_agents import make_orch, writer

USER = UserAccess(user_id="u", role=Role(name="all", domains=["*"]))
QUESTION = "How many account reconciliations are there?"
SQL = "SELECT COUNT(*) AS n FROM lakehouse_mvpai.silver.adra_account_facts"


@pytest.fixture(scope="module")
def kb() -> Knowledge:
    return Knowledge.load()


def routed(company: str, **extra):
    return fake.tool_calls([("route", {"classification": "simple_data", "company": company, **extra})])


def answering(company: str):
    return ([routed(company), fake.tool_call("submit_sql", {"sql": SQL, "explanation": "Counted."})],
            [writer("The count is in the table below.")])


async def ask(kb, message, sql_script, resp_script=None, server=None, **settings):
    orch, sql_p, _, server, sink = make_orch(kb, sql_script, resp_script or [fake.text("unused")], server, **settings)
    env = await orch.answer(message, USER)
    return env, sql_p, server, sink


async def test_a_data_question_without_a_company_asks_which_one(kb):
    env, sql_p, server, sink = await ask(kb, QUESTION, [routed("missing")])
    assert env.status == "clarification" and env.debug.mode == "clarify"
    assert env.answer.startswith("Which company do you mean?") and "100" in env.answer and "561" in env.answer
    assert env.options == [f"{QUESTION} (company 100)", f"{QUESTION} (company 561)", f"{QUESTION} (for all companies)"]
    assert len(sql_p.calls) == 1 and env.debug.sql == []  # no query was written for the figures
    assert all("as value" in q.lower() for q in server.queries)  # only the list of companies was read
    assert any(e.name == "ask_company" for e in sink.events)


@pytest.mark.parametrize("choice", ["(company 100)", "(for all companies)"])
async def test_a_chosen_option_is_answered_even_if_the_router_still_says_missing(kb, choice):
    sql_script, resp = answering("missing")
    env, _, _, _ = await ask(kb, f"{QUESTION} {choice}", sql_script, resp)
    assert env.status == "answered" and env.options == []


@pytest.mark.parametrize("company", ["named", "all_or_by_company", "not_needed", ""])
async def test_no_company_question_unless_the_router_finds_it_missing(kb, company):
    sql_script, resp = answering(company)
    env, _, _, _ = await ask(kb, QUESTION, sql_script, resp)
    assert env.status == "answered"


async def test_asking_can_be_switched_off(kb):
    sql_script, resp = answering("missing")
    env, _, _, _ = await ask(kb, QUESTION, sql_script, resp, clarify_missing_company=False)
    assert env.status == "answered"


@pytest.mark.parametrize("rows", [[["100", 5]], []])
async def test_nothing_to_choose_is_not_asked(kb, rows):
    def responder(sql):
        if "as value" in sql.lower():
            return [("value", S), ("row_count", L)], rows
        return data_responder(sql)

    sql_script, resp = answering("missing")
    env, _, _, _ = await ask(kb, QUESTION, sql_script, resp, server=FakeMcpServer(responder))
    assert env.status == "answered"


async def test_a_failed_company_lookup_does_not_block_the_question(kb):
    def responder(sql):
        if "as value" in sql.lower():
            raise ValueError("warehouse error")
        return data_responder(sql)

    sql_script, resp = answering("missing")
    env, _, _, _ = await ask(kb, QUESTION, sql_script, resp, server=FakeMcpServer(responder))
    assert env.status == "answered"


async def test_an_unclear_request_shows_the_routers_question_and_readings(kb):
    options = ["Total acquisition cost of fixed assets", "Total net book value of fixed assets"]
    env, _, server, _ = await ask(kb, "what is the asset value?", [
        routed("missing", options=options, clarify_question="Do you mean cost or net book value?")])
    assert env.status == "clarification" and env.options == options
    assert env.answer.startswith("Do you mean cost or net book value?") and server.queries == []


@pytest.mark.parametrize("question, area", [
    ("How many fixed assets are there in each asset class?", "fa"),
    ("How many reconciliations are pending closure in the latest period?", "recon"),
    ("Show reconciling item amounts.", "recon"),
    ("How many Fynapse journal lines are there for each business event?", "subledger"),
    ("How many assets does the company own?", "fa"),
])
async def test_company_choices_come_only_from_the_area_of_the_question(kb, question, area):
    deps, server = make_deps(kb=kb)
    tables = _area_tables(deps, USER, question)
    assert tables and {kb.tables[t].meta.domain for t in tables} == {area}
    await company_clarification(deps, USER, question, question)
    assert server.queries  # companies were read
    allowed = {kb.tables[t].meta.fqn for t in kb.searchable([area])}
    assert all(any(fqn in q for fqn in allowed) for q in server.queries)


async def test_the_router_can_ask_an_open_question_without_options(kb):
    env, sql_p, server, _ = await ask(kb, "show me the balance for that account", [
        routed("not_needed", clarify_question="Which account do you mean?")])
    assert env.status == "clarification" and env.answer == "Which account do you mean?" and env.options == []
    assert len(sql_p.calls) == 1 and server.queries == []


@pytest.mark.parametrize("options", [["Fixed assets: total cost", "Fixed assets: total net book value"], []])
async def test_the_quick_sql_step_can_ask_the_user_instead_of_guessing(kb, options):
    script = [routed("named"), fake.tool_call("submit_sql", {
        "sql": "", "explanation": "", "ask_user": "Do you mean cost or net book value?", "options": options})]
    env, sql_p, server, sink = await ask(kb, QUESTION, script)
    assert env.status == "clarification" and env.debug.mode == "clarify" and env.options == options
    assert env.answer.startswith("Do you mean cost or net book value?")
    assert len(sql_p.calls) == 2 and env.debug.sql == []  # no further agent was started and no figure query ran


async def test_the_quick_sql_step_still_hands_over_what_it_cannot_answer(kb):
    script = [routed("named"), fake.tool_call("submit_sql", {"sql": "", "explanation": "", "cannot_answer": "two steps"}),
              fake.tool_call("submit_result", {"status": "partial", "answer": "Not available."})]
    env, _, _, _ = await ask(kb, QUESTION, script, [writer("That is not available.")])
    assert env.status == "partial" and env.debug.mode == "fast->react"


async def test_the_analysis_can_ask_after_looking_further(kb):
    options = ["Total for the operating account", "Total for the payroll account"]
    script = [fake.tool_calls([("route", {"classification": "complex", "company": "named"})]),
              fake.tool_call("submit_result", {"status": "clarification", "answer": "Which account do you mean?",
                                               "alternatives": options})]
    env, _, _, _ = await ask(kb, "compare the account totals", script, [writer("Which account do you mean?")])
    assert env.status == "clarification" and env.options == options and env.answer == "Which account do you mean?"


def test_every_stage_is_told_to_ask_instead_of_guessing(kb):
    orch = make_orch(kb, [fake.text("x")], [fake.text("x")])[0]
    prompts = {a: " ".join(load_prompt(a).split()) for a in ("fast_sql", "sql", "answer_writer")}
    assert "do not guess" in prompts["fast_sql"] and "`ask_user`" in prompts["fast_sql"]
    assert "so the user can be asked" in prompts["sql"]
    assert "only the question to the user" in prompts["answer_writer"]
    assert "ask the user instead of guessing" in " ".join(orch.supervisor.system_prompt.split())
    assert {"ask_user", "options"} <= set(SUBMIT_SQL.input_schema["properties"])


def test_the_router_is_told_when_to_ask(kb):
    properties = ROUTE_SPEC.input_schema["properties"]
    assert properties["company"]["enum"] == ["named", "all_or_by_company", "missing", "not_needed"]
    assert "not clear" in properties["clarify_question"]["description"]
    orch = make_orch(kb, [fake.text("x")], [fake.text("x")])[0]
    prompt = " ".join(orch.supervisor.system_prompt.split())
    assert "Before reading data" in prompt and "the user is then asked which one" in prompt
