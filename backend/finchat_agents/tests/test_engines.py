"""The engine contract: the core finds an engine by its REACT_ENGINE value and never imports one by name."""
from __future__ import annotations

import inspect
import re
import sys
import types

import pytest
from pydantic import ValidationError

from finchat_agents.config import ENGINE_MODULES, PACKAGE_DIR, Settings
from finchat_agents.llm import fake
from finchat_agents.llm.fake import FakeProvider
from finchat_agents.runtime import engine as eng
from finchat_agents.runtime.agent import Agent

from .conftest import handle


@pytest.mark.parametrize("name", list(ENGINE_MODULES))
def test_every_engine_keeps_the_contract(name):
    engine = eng.load_engine(name)
    if engine is None and name != eng.DEFAULT_ENGINE:
        pytest.skip(f"{ENGINE_MODULES[name]} is not here (each engine can live in a repository of its own)")
    assert engine is not None and engine.name == name and engine.contract == eng.CONTRACT
    wanted = set(inspect.signature(eng.default_engine().run).parameters)
    assert wanted <= set(inspect.signature(engine.run).parameters) and inspect.iscoroutinefunction(engine.run)


def test_the_core_never_imports_an_engine_by_name():
    hits = [str(p) for p in PACKAGE_DIR.rglob("*.py") if not {"tests", "eval", "docs"} & set(p.relative_to(PACKAGE_DIR).parts)
            and re.search(r"^\s*(from|import)\s+finchat_engine_", p.read_text(encoding="utf-8"), re.M)]
    assert hits == []


def test_engines_do_not_import_each_other():
    for module in ENGINE_MODULES.values():
        folder = PACKAGE_DIR.parent / module
        others = "|".join(m for m in ENGINE_MODULES.values() if m != module)
        assert not [p for p in folder.glob("*.py") if re.search(rf"^\s*(from|import)\s+({others})", p.read_text(encoding="utf-8"), re.M)]


@pytest.mark.parametrize("name", ["anthropic_sdk", "claude_agent_sdk"])
async def test_a_missing_engine_package_means_the_python_engine(name, monkeypatch, make_ctx, sink, caplog):
    monkeypatch.setitem(sys.modules, ENGINE_MODULES[name], None)  # as if the package were not installed
    monkeypatch.setattr(eng, "_missing", set())
    ctx = make_ctx()
    ctx.extras["react_engine"] = name
    for _ in range(2):
        result = await Agent("supervisor", "s", handle(FakeProvider([fake.text("hello")]))).run("q", ctx)
        assert result.answer == "hello"
    assert {e.payload["engine"] for e in sink.events if e.type == "agent_start"} == {"own"}
    assert len([r for r in caplog.records if "is not installed" in r.message]) == 1  # said once


def test_the_python_engine_is_required(monkeypatch):
    monkeypatch.setitem(sys.modules, ENGINE_MODULES["own"], None)
    with pytest.raises(RuntimeError, match="always needs the Python engine"):
        eng.select_engine({}, "supervisor", handle(FakeProvider([])))


def _new_engine(monkeypatch, contract):
    async def run(**kw):
        return eng.LoopResult(status="final", text="from the new engine", stop_reason="final", steps=1, llm_calls=1)

    module = types.ModuleType("finchat_engine_demo")
    module.ENGINE = eng.Engine(name="demo", applies=lambda extras, agent, llm: True, run=run, contract=contract)
    monkeypatch.setitem(sys.modules, "finchat_engine_demo", module)


async def test_a_new_engine_needs_no_core_change(monkeypatch, make_ctx):
    _new_engine(monkeypatch, eng.CONTRACT)
    ctx = make_ctx()
    ctx.extras["react_engine"] = "demo"
    assert (await Agent("supervisor", "s", handle(FakeProvider([]))).run("q", ctx)).answer == "from the new engine"


def test_an_engine_for_another_contract_is_refused(monkeypatch):
    _new_engine(monkeypatch, eng.CONTRACT + 1)
    with pytest.raises(RuntimeError, match="install matching versions"):
        eng.load_engine("demo")


def test_a_misspelt_engine_stops_the_app():
    for bad in ("claude", "own ", "../x", ""):
        with pytest.raises(ValidationError, match="REACT_ENGINE"):
            Settings(react_engine=bad)
    assert all(Settings(react_engine=n).react_engine == n for n in ENGINE_MODULES)
