"""The kit is used in other projects: nothing of the chatbot, its business or its client may get into it."""
from __future__ import annotations

import re
from pathlib import Path

from text2sql_kit.config import ENGINE_MODULES

KIT = Path(__file__).resolve().parents[1]


def test_the_kit_knows_nothing_of_the_chatbot():
    code = [p for p in KIT.rglob("*") if p.suffix in (".py", ".md", ".toml", ".txt") and "__pycache__" not in p.parts]
    assert len(code) > 30
    for p in code:
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+finchat", text, re.M), p
        if "tests" not in p.parts:
            assert not re.search(r"finchat|finance_chat|kpmg|lakehouse_|adra|fynapse|\binsurance\b", text, re.I), p


def test_engines_do_not_import_each_other():
    for module in ENGINE_MODULES.values():
        file = KIT.parent / (module.replace(".", "/") + ".py")
        assert not file.exists() or not re.search(r"^\s*(from|import)\s+(text2sql_kit\.engines|\.)", file.read_text(encoding="utf-8"), re.M)
