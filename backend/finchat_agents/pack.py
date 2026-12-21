"""The industry pack: the folder with everything that differs per industry (INDUSTRY, default insurance).

finchat_pack_<industry>/
  pack.yaml               wording and fixed replies (the model below)
  knowledge_base/         table pages, domains, concepts, rules, glossary, joins, examples
  rbac.yaml               role -> business areas
  summary_metrics.yaml    the scheduled summary cards
  questions.yaml          questions with known answers (eval/run.py)

Prompts are written with __PACK_<WORD>__ in place of industry wording; `with_pack` fills it in when they are loaded.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from text2sql_kit.config import Entity, Layers

from .config import get_settings

CONTRACT = 1  # raise it when an older pack.yaml would no longer work
_TOKEN = re.compile(r"__PACK_([A-Z_]+?)__")


class PackError(RuntimeError):
    pass


class Wording(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)

    audience: str
    field: str
    data: str
    area: str
    area_or: str
    area_list: str
    subject: str
    subject_or: str
    guard_topics: str
    route_topics: str
    first_meaning: str


class Replies(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)

    confidentiality: str
    out_of_scope: str
    harmful: str
    greeting: str
    thanks: str
    farewell: str


class Pack(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)

    contract: int
    version: str = "0.0.0"  # of the pack's content: on every evaluation result, so a change can be traced
    name: str
    assistant_name: str
    layers: Layers
    entity: Entity
    wording: Wording
    replies: Replies

    def fill(self, text: str) -> str:
        words = {"ASSISTANT_NAME": self.assistant_name, "ENTITY": self.entity.one, "ENTITIES": self.entity.many,
                 "LAYER_CHOICE": self._layer_choice(), "LAYER_RETRY": self._layer_retry(),
                 **{k.upper(): v for k, v in self.wording.model_dump().items()}}

        def word(m: re.Match[str]) -> str:
            if m.group(1) not in words:
                raise PackError(f"unknown pack word {m.group(0)}")
            return words[m.group(1)]

        return _TOKEN.sub(word, text)

    def _layer_choice(self) -> str:
        b, d = self.layers.business, self.layers.detail
        if not b:
            return "Read their columns and notes."
        return (f"{b.capitalize()} first: take a {b} table when it has the measure, detail and\n   filters needed; use {d} only "
                f"for what {b} does not cover (raw detail, master data, history, exchange rates, POs).")

    def _layer_retry(self) -> str:
        return f"a {self.layers.business} table instead of {self.layers.detail}, " if self.layers.business else ""


def load_pack(folder: Path) -> Pack:
    file = folder / "pack.yaml"
    if not file.is_file():
        raise PackError(f"industry pack not found: {file}. Deploy the pack next to finchat_agents or install it, and check "
                        "INDUSTRY")
    try:
        pack = Pack.model_validate(yaml.safe_load(file.read_text(encoding="utf-8")) or {})
    except (ValidationError, yaml.YAMLError) as exc:
        raise PackError(f"{file} is not valid: {exc}") from exc
    if pack.contract != CONTRACT:
        raise PackError(f"{file} is written for pack format {pack.contract}, this core reads {CONTRACT}")
    return pack


@lru_cache(maxsize=1)
def get_pack() -> Pack:
    return load_pack(get_settings().pack_path)


def with_pack(text: str) -> str:
    return get_pack().fill(text)
