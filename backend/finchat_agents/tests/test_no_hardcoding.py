"""Values that differ between clients live only in knowledge_base/client.yaml, never in the other knowledge files."""
from __future__ import annotations

import re

import pytest

from finchat_agents.config import CATALOG_TOKEN
from finchat_agents.knowledge.loader import KNOWLEDGE_DIR, Knowledge, KnowledgeError, client_values

# files that describe the data model and business meaning, used by every client
SHARED = [KNOWLEDGE_DIR / "rules.md", KNOWLEDGE_DIR / "glossary.md", KNOWLEDGE_DIR / "joins.yaml",
          *sorted((KNOWLEDGE_DIR / "domains").glob("*.md")), *sorted((KNOWLEDGE_DIR / "concepts").glob("*.yaml")),
          *sorted((KNOWLEDGE_DIR / "tables").glob("*.md"))]
ACCOUNT_NUMBER = re.compile(r"(?<![\w.,-])[1-9]\d{5}(?![\w.,]\d)\b")  # a six digit ledger account


def test_no_account_numbers_in_the_shared_knowledge():
    found = [f"{p.name}: {m.group(0)}" for p in SHARED if p.exists() for m in ACCOUNT_NUMBER.finditer(p.read_text(encoding="utf-8"))]
    assert not found, "put these in knowledge_base/client.yaml and write __NAME__ instead: " + ", ".join(found[:10])


def test_no_client_value_is_typed_outside_the_client_file():
    values = [v for v in client_values(KNOWLEDGE_DIR).values() if len(v) >= 4]
    rules = [p for p in SHARED if p.exists() and p.parent.name in ("domains", "concepts") or p.name == "rules.md"]
    found = [f"{p.name}: {v}" for p in rules for v in values
             if re.search(rf"(?<![\w]){re.escape(v)}(?![\w])", p.read_text(encoding="utf-8"))]
    assert not found, found


def test_the_values_are_filled_in_when_the_knowledge_loads():
    kb = Knowledge.load()
    text = " ".join([kb.rules, *kb.domain_notes.values(), kb.concept_context([(c, set()) for c in kb.concepts])])
    assert not re.search(r"__[A-Z][A-Z0-9_]+__", text)
    assert f"'{client_values(KNOWLEDGE_DIR)['CASH_ACCOUNT_PREFIX']}%'" in text


def test_a_missing_value_stops_the_load(tmp_path):
    (tmp_path / "tables").mkdir()
    (tmp_path / "rules.md").write_text("Cash accounts start with __CASH_ACCOUNT_PREFIX__.", encoding="utf-8")
    with pytest.raises(KnowledgeError, match="CASH_ACCOUNT_PREFIX"):
        Knowledge.load(tmp_path)


def test_the_generated_index_keeps_the_tokens():
    kb = Knowledge.load(catalog=CATALOG_TOKEN)
    assert "__CASH_ACCOUNT_PREFIX__" in " ".join(kb.domain_notes.values())
