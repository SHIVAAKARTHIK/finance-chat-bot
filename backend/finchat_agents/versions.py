"""Which prompts, knowledge and guardrails gave an answer (RECORD_VERSIONS_ENABLED).

Short fingerprints of the files, made once when the app starts and stored with the steps of every question (step "versions" in
finance_chat_message_events). Two answers with the same fingerprint were made with the same text. No file content is stored."""
from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

import text2sql_kit
from text2sql_kit import __version__ as kit_version

from .config import Settings
from .pack import get_pack

SUFFIXES = {".md", ".yaml", ".yml"}


def fingerprint(folders: Iterable[Path]) -> str:
    """Same text, same fingerprint: line endings and the place of the folder do not matter."""
    digest = hashlib.sha256()
    for folder in folders:
        for file in sorted(f for f in folder.rglob("*") if f.is_file() and f.suffix in SUFFIXES):
            digest.update(file.relative_to(folder).as_posix().encode() + b"\0")
            digest.update(file.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()[:12]


def versions(s: Settings) -> dict[str, str]:
    out = {
        "prompts": fingerprint([Path(__file__).parent / "agents" / "prompts", Path(text2sql_kit.__file__).parent / "prompts"]),
        "knowledge": fingerprint([s.knowledge_path]),
        "pack": get_pack().version,
        "kit": kit_version,
    }
    if s.knowledge_version:
        out["knowledge_version"] = s.knowledge_version
    if s.guardrails_enabled:
        out["guardrails"] = fingerprint([s.resolve_path(s.guardrails_dir)])
    return out
