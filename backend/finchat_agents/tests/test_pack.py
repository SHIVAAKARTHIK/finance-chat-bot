"""The industry pack: all industry wording and files come from finchat_pack_<INDUSTRY>; the core has none of its own."""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from finchat_agents.config import PACKAGE_DIR, Settings
from finchat_agents.pack import CONTRACT, PackError, get_pack, load_pack

PACK = Settings(_env_file=None, industry="insurance").pack_path  # next to the code, or industries/insurance on its branch


def test_the_default_pack_is_insurance_and_complete():
    s = Settings(_env_file=None)
    assert s.pack_path == PACK and get_pack().name == "insurance"
    assert s.knowledge_path in [PACKAGE_DIR.parent / n / "insurance" for n in ("finchat_knowledge", "finchat-knowledge")] and s.rbac_path.is_file() and s.summary_metrics_path.is_file()


def test_the_content_of_an_industry_branch_is_found_in_the_package(tmp_path, monkeypatch):
    from finchat_agents import config

    monkeypatch.setattr(config, "PACKAGE_DIR", tmp_path / "finchat_agents")
    s = Settings(_env_file=None, industry="health")
    assert s.pack_path == tmp_path / "finchat_pack_health"
    inside = tmp_path / "finchat_agents" / "industries" / "health"
    inside.mkdir(parents=True)
    (inside / "pack.yaml").write_text("x", encoding="utf-8")
    assert s.pack_path == inside and s.rbac_path == inside / "rbac.yaml"


def test_where_the_knowledge_base_is_looked_for(tmp_path, monkeypatch):
    from finchat_agents import config

    monkeypatch.setattr(config, "PACKAGE_DIR", tmp_path / "finchat_agents")
    shared, own = tmp_path / "finchat_knowledge" / "health", tmp_path / "finchat_pack_health" / "knowledge_base"
    s = Settings(_env_file=None, industry="health")
    assert s.knowledge_path == shared and s.knowledge_version == ""  # named in the error when it is missing
    (own / "tables").mkdir(parents=True)
    assert s.knowledge_path == shared  # empty folders left behind by a move do not count
    (own / "tables" / "silver.t.md").write_text("x", encoding="utf-8")
    assert s.knowledge_path == own and s.summary_metrics_path == own.parent / "summary_metrics.yaml"  # the layout before the split
    shared.mkdir(parents=True)
    with pytest.raises(ValueError, match="two knowledge bases"):
        _ = s.knowledge_path
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / "VERSION").write_text("2.1.0\n", encoding="utf-8")
    (other / "summary_metrics.yaml").write_text("{}", encoding="utf-8")
    chosen = Settings(_env_file=None, industry="health", knowledge_dir=str(other))
    assert chosen.knowledge_path == other and chosen.knowledge_version == "2.1.0" and chosen.summary_metrics_path == other / "summary_metrics.yaml"
    # PACK_DIR without a knowledge base never falls back to the tables of another industry
    assert Settings(_env_file=None, pack_dir=str(tmp_path / "x")).knowledge_path == tmp_path / "x" / "knowledge_base"


def test_the_knowledge_folder_can_have_the_name_of_its_repository(tmp_path, monkeypatch):
    from finchat_agents import config

    monkeypatch.setattr(config, "PACKAGE_DIR", tmp_path / "finchat-agent")
    named_as_repo = tmp_path / "finchat-knowledge" / "health"
    named_as_repo.mkdir(parents=True)
    assert Settings(_env_file=None, industry="health").knowledge_path == named_as_repo


def test_the_knowledge_repository_holds_no_code_prompts_or_access():
    root = Settings(_env_file=None).knowledge_path.parent
    files = [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]
    assert files and {p.suffix for p in files} <= {".md", ".yaml", ".yml", ""}
    assert not {"rbac.yaml", "pack.yaml", "prompts"} & {part for p in files for part in p.relative_to(root).parts}
    assert re.fullmatch(r"\d+\.\d+\.\d+", (root / "insurance" / "VERSION").read_text(encoding="utf-8").strip())


def test_every_word_in_the_prompts_exists_and_is_filled():
    from finchat_agents.agents.specialists import load_prompt

    names = [p.stem for p in (PACKAGE_DIR / "agents" / "prompts").glob("*.md")]
    assert names and not [n for n in names if "__PACK_" in load_prompt(n)]
    with pytest.raises(PackError, match="unknown pack word"):
        get_pack().fill("a __PACK_NOPE__ word")


def test_the_prompts_name_no_industry_themselves():
    texts = [*(PACKAGE_DIR / "agents" / "prompts").glob("*.md"), *(PACKAGE_DIR / "guardrails" / "overrides").glob("*.md"),
             PACKAGE_DIR / "guardrails" / "application_notes.md"]
    for p in texts:
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"insur|KPMG|finance (?:question|user|data|and)", text, re.I), p.name


def test_the_common_repository_holds_no_industry_content():
    """These files are the same for every industry; an industry's own files are on its branch or in the knowledge repository."""
    assert not [p for p in (PACKAGE_DIR / "reference").rglob("*") if p.is_file()]
    texts = [PACKAGE_DIR / "guardrails" / "guardrail.yaml.example", *(PACKAGE_DIR / "eval").glob("*.yaml"),
             *(PACKAGE_DIR / "config" / "environments").glob("*.example.yaml")]
    for p in texts:
        assert not re.search(r"insurance|premium|underwrit|KPMG", re.sub(r"finchat_\w+", "", p.read_text(encoding="utf-8")), re.I), p.name


def test_the_code_names_no_industry_itself():
    """Adding or widening an industry is a change of pack.yaml, never of code. Texts only; comments may give examples."""
    found = []
    for p in PACKAGE_DIR.rglob("*.py"):
        if p.relative_to(PACKAGE_DIR).parts[0] in ("tests", "eval", "docs", "ci", ".venv"):  # not part of the running app
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                and n.body and isinstance(n.body[0], ast.Expr)}
        found += [f"{p.name}:{n.lineno}: {n.value[:80]}" for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and id(n) not in docs and re.search(r"insuranc|KPMG|finance (?:assistant|question|user|data|and|or)|accounting", n.value, re.I)]
    # the default of INDUSTRY, and an example in its error message
    assert [f for f in found if not re.search(r"^config.py:\d+: (?:insurance$|INDUSTRY must be)", f)] == []


def test_guardrail_texts_use_the_words_of_the_pack():
    from finchat_agents.guardrails.loader import Guardrails, Pack as GuardrailPack

    rails = Guardrails([GuardrailPack(id="x", body="About __PACK_AREA_OR__: {DOMAIN} {TOPICS}")], {"DOMAIN": "__PACK_SUBJECT__ data"},
                       {"TOPICS": ["__PACK_FIELD__ reports"]}, notes="For __PACK_AREA__.")
    words = get_pack().wording
    assert rails._rendered["x"] == f"About {words.area_or}: {words.subject} data - {words.field} reports"
    assert rails.notes == f"For {words.area}." and rails.value("DOMAIN") == f"{words.subject} data"


def _copy(tmp_path: Path, **changes) -> Path:
    data = yaml.safe_load((PACK / "pack.yaml").read_text(encoding="utf-8")) | changes
    (tmp_path / "pack.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return tmp_path


def test_a_wrong_pack_stops_the_app_with_a_clear_message(tmp_path):
    with pytest.raises(PackError, match="industry pack not found"):
        load_pack(tmp_path)
    with pytest.raises(PackError, match="pack format"):
        load_pack(_copy(tmp_path, contract=CONTRACT + 1))
    with pytest.raises(PackError, match="wording"):
        load_pack(_copy(tmp_path, wording={"field": "health"}))
    with pytest.raises(PackError, match="surprise"):
        load_pack(_copy(tmp_path, surprise="x"))
    with pytest.raises(ValidationError, match="INDUSTRY"):
        Settings(_env_file=None, industry="../x")


HEALTH = {
    "contract": 1, "name": "health", "assistant_name": "Health Chat",
    "layers": {"detail": "refined"}, "entity": {"one": "hospital", "many": "hospitals"},
    "wording": {"audience": "hospital teams", "field": "health", "data": "health data", "area": "health",
                "area_or": "health", "area_list": "health", "subject": "health services", "subject_or": "health services",
                "guard_topics": "- Questions about admissions and wards are `allow`.",
                "route_topics": "    A question about admissions is a data request.",
                "first_meaning": "- The user works in a hospital."},
    "replies": {"confidentiality": "No.", "out_of_scope": "I can only help with health questions.", "harmful": "No.",
                "greeting": "- Hello! Ask me about your health data.", "thanks": "- Welcome.", "farewell": "- Bye."},
}
PAGE = """---
name: admissions
catalog: __CATALOG__
schema: refined
layer: refined
domain: wards
type: table
status: active
purpose: One row per hospital admission
grain: one row per admission
primary_key: [ADMISSION_ID]
---

# admissions

One row per hospital admission.

## Columns

| Column | Type | Meaning | Values | Expression |
|---|---|---|---|---|
| `ADMISSION_ID` | string | Admission number |  | `ADMISSION_ID` |
| `WARD` | string | Ward name |  | `WARD` |
"""
PROBE = """
import json
from finchat_agents.agents import greeting
from finchat_agents.agents.specialists import load_prompt
from finchat_agents.agents.supervisor import ROUTE_SPEC
from finchat_agents.agents.tidy import business_words
from finchat_agents.config import get_settings
from text2sql_kit.access.rbac import AccessConfig
from finchat_agents.guardrails.replies import out_of_scope_reply
from text2sql_kit.knowledge.loader import Knowledge
import finchat_agents.agents.orchestrator, finchat_agents.api.app
from finchat_agents.memory.user_memory import asks_all_entities
from finchat_agents.storage import aiops
from finchat_agents.guardrails.output_checks.filters import INTERNAL_DATA
no_gold = Knowledge.load(gold=False)
names = ["input_guard", "supervisor", "knowledge", "sql", "fast_sql", "catalog", "analyst", "answer_writer", "summary", "summary_cards"]
kb = Knowledge.load()
AccessConfig.load(get_settings().rbac_path)
print(json.dumps({"tables": sorted(kb.tables), "found": [h.table for h in kb.search("admissions per ward")] if hasattr(kb, "search") else [],
  "hello": greeting.reply("greeting"), "oos": out_of_scope_reply(None), "words": business_words("It is not in the catalog."),
  "prompts": {n: load_prompt(n) for n in names}, "route": ROUTE_SPEC.model_dump_json(),
  "all": asks_all_entities("show all hospitals"), "target": aiops.check_target(aiops.APP_CATALOG, aiops.ALLOWED_SCHEMA, "finance_chat_messages"),
  "ddl": aiops.ddl_statements()[0][:90], "gold_off": no_gold.gold_off, "rules": no_gold.rules}))
"""


def test_a_second_industry_needs_no_core_change(tmp_path):
    """A made-up health pack, in a process of its own: its words and its tables are used, and nothing of insurance is left."""
    kb = tmp_path / "knowledge_base"
    (kb / "tables").mkdir(parents=True)
    (tmp_path / "pack.yaml").write_text(yaml.safe_dump(HEALTH), encoding="utf-8")
    (tmp_path / "rbac.yaml").write_text("default_role: null\ndomains: {wards: Wards}\nroles: {all: {domains: ['*'], pii_allowed: false}}\n", encoding="utf-8")
    (kb / "tables" / "refined.admissions.md").write_text(PAGE, encoding="utf-8")
    (kb / "rules.md").write_text("# Rules\n\n- Count admissions with ADMISSION_ID.\n", encoding="utf-8")
    (kb / "glossary.md").write_text("# Glossary\n", encoding="utf-8")
    env = {**os.environ, "APP_CATALOG": "health_app", "APP_SCHEMA": "chat_store", "PACK_DIR": str(tmp_path), "PYTHONPATH": str(PACKAGE_DIR.parent), "PYTHONIOENCODING": "utf-8"}
    for k in ("RBAC_FILE", "KNOWLEDGE_DIR", "SUMMARY_METRICS_FILE"):
        env.pop(k, None)
    run = subprocess.run([sys.executable, "-c", PROBE], env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stderr[-1500:]
    out = json.loads(run.stdout.strip().splitlines()[-1])
    assert out["tables"] == ["refined.admissions"]
    assert out["hello"] == "- Hello! Ask me about your health data." and out["oos"] == "I can only help with health questions."
    assert out["words"] == "It is not in the health data I can access."
    assert "supervisor of Health Chat, an assistant for hospital teams" in out["prompts"]["supervisor"]
    assert "admissions and wards" in out["prompts"]["input_guard"]
    assert "names no hospital covers all hospitals" in out["prompts"]["fast_sql"] and "which hospital" in out["route"] and out["all"]
    assert out["target"] == "health_app.chat_store.finance_chat_messages" and "health_app.chat_store.finance_chat_" in out["ddl"]
    assert out["gold_off"] is False  # there is no business layer to switch off
    said = json.dumps([out["prompts"], out["rules"], out["route"]])
    assert not re.search(r"\b(gold|silver)\b", said, re.I)
    assert "insurance" not in json.dumps(out).lower() and "KPMG" not in json.dumps(out)


def test_layers_and_entity_are_checked(tmp_path):
    for bad in ({"detail": "silver", "business": "silver"}, {"business": "gold"}, {"detail": "Sil ver"}):
        with pytest.raises(PackError, match="layers"):
            load_pack(_copy(tmp_path, layers=bad))
    with pytest.raises(PackError, match="entity"):
        load_pack(_copy(tmp_path, entity={"one": "company"}))


def test_a_page_in_an_unknown_layer_is_an_error():
    from text2sql_kit.knowledge.loader import Knowledge

    kb = Knowledge.load()
    page = kb.tables["silver.adra_account_facts"]
    kb.tables[page.id] = page.model_copy(update={"meta": page.meta.model_copy(update={"layer": "platinum"})})
    assert any("layer 'platinum' is not in pack.yaml" in e for e in kb.validate()[0])


def test_the_app_tables_never_go_into_a_data_layer():
    from finchat_agents.storage.aiops import StorageError, app_schema, check_target

    layers = get_pack().layers.names
    assert app_schema("aiops", layers) == "aiops"
    for bad in ("silver", "GOLD", "bronze", "default", "information_schema"):
        with pytest.raises(RuntimeError, match="data schema"):
            app_schema(bad, layers)
    for schema, table in (("chat_store", "finance_chat_messages"), ("aiops", "other"), ("gold", "finance_chat_messages")):
        with pytest.raises(StorageError):
            check_target("lakehouse_mvpai", schema, table)  # only the configured schema and our own tables
    for bad in ({"app_schema": ""}, {"app_schema": "a; DROP"}, {"app_catalog": "x.y"}):
        with pytest.raises(ValidationError, match="APP_CATALOG"):
            Settings(_env_file=None, **bad)


async def test_a_pack_can_switch_the_question_off(monkeypatch):
    """entity.ask: false -> a question that names no company is answered for all of them."""
    from finchat_agents.agents import orchestrator
    from text2sql_kit.knowledge.loader import Knowledge

    from .test_clarification import QUESTION, answering, ask

    kb = Knowledge.load()
    quiet = get_pack().model_copy(update={"entity": get_pack().entity.model_copy(update={"ask": False})})
    monkeypatch.setattr(orchestrator, "get_pack", lambda: quiet)
    env, _, _, _ = await ask(kb, QUESTION, *answering("missing"))
    assert env.status != "clarification"
