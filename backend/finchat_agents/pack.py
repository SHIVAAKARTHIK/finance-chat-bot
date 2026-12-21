"""The industry pack: the folder with everything that differs per industry (INDUSTRY, default insurance).

finchat_pack_<industry>/
  pack.yaml               wording and fixed replies (the model below)
  knowledge_base/         table pages, domains, concepts, rules, glossary, joins, examples
  rbac.yaml               role -> business areas
  summary_metrics.yaml    the scheduled summary cards

Prompts are written with __PACK_<WORD>__ in place of industry wording; `with_pack` fills it in when they are loaded.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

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


class Layers(BaseModel):
    """The table layers of this industry's Databricks. A layer's name is also the name of its schema."""

    model_config = ConfigDict(extra="forbid", str_min_length=1)

    detail: str  # cleaned source data; always there
    business: str | None = None  # ready-made business tables, preferred when they fit; none = only detail tables
    others: list[str] = Field(default_factory=list)  # may have pages, get no preference

    @model_validator(mode="after")
    def _check(self) -> "Layers":
        if len(set(self.names)) != len(self.names) or not all(re.fullmatch(r"[a-z]\w*", n) for n in self.names):
            raise ValueError("layers must be different lower-case schema names")
        return self

    @property
    def names(self) -> list[str]:
        return [n for n in (*self.others, self.detail, self.business) if n]


class Entity(BaseModel):
    """What the data is split by, e.g. company or hospital. A question that names none is asked about, when `ask`."""

    model_config = ConfigDict(extra="forbid", str_min_length=1)

    one: str
    many: str
    ask: bool = True


class Pack(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)

    contract: int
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
