"""Collect facts (code, config-driven) and rank / select them.

Each metric SQL runs for the current and the previous period of every scope (e.g. entity) through run_sql's
guardrails with the service role. A fact = one metric (or one group of it) for one scope: current and previous value,
change and its labels. Ranking, flagging and the reasons of a change (which accounts, companies or sources moved) are plain
code with thresholds and queries from config.
"""
from __future__ import annotations

import datetime as dt
import math
import re
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from text2sql_kit.access.rbac import UserAccess
from ..config import with_catalog
from text2sql_kit.runtime.tools import ToolError
from text2sql_kit.tools.deps import DataDeps
from text2sql_kit.tools.run_sql import execute_guarded


class Thresholds(BaseModel):
    min_change_pct: float = 10
    flag_change_pct: float = 25
    min_abs: float = 1
    top_n: int = 5
    max_per_scope: int = 2  # cards about one scope (company) while others have something to show


class Driver(BaseModel):
    """Who or what moved a metric. The query compares both periods at once and returns grp, value, previous, the largest change
    first; {prev_x} is the previous period's {x}, {grp} the group of the metric."""

    by: str
    sql: str


class MetricSpec(BaseModel):
    id: str
    domain: str
    name: str
    periods: str
    tables: list[str] = Field(default_factory=list)
    sql: str
    unit: str = ""  # e.g. items, company currency
    better: Literal["", "lower", "higher"] = ""  # which direction is good news; empty = neither
    drivers: list[Driver] = Field(default_factory=list)
    min_abs: float | None = None  # from this change on it matters; ranking counts how many times it was passed
    min_change_pct: float | None = None
    flag_change_pct: float | None = None


class SummaryConfig(BaseModel):
    defaults: Thresholds = Field(default_factory=Thresholds)
    period_sets: dict[str, dict[str, str]]
    metrics: list[MetricSpec]

    def thresholds(self, m: MetricSpec) -> Thresholds:
        d = self.defaults
        return Thresholds(
            min_change_pct=m.min_change_pct if m.min_change_pct is not None else d.min_change_pct,
            flag_change_pct=m.flag_change_pct if m.flag_change_pct is not None else d.flag_change_pct,
            min_abs=m.min_abs if m.min_abs is not None else d.min_abs,
            top_n=d.top_n, max_per_scope=d.max_per_scope,
        )

    @property
    def domains(self) -> list[str]:
        return list(dict.fromkeys(m.domain for m in self.metrics))


def load_config(path: Path | str, catalog: str | None = None) -> SummaryConfig:
    """`catalog`: this environment's Databricks catalog; the queries are written with one name and rewritten to it."""
    text = Path(path).read_text(encoding="utf-8")
    cfg = SummaryConfig.model_validate(yaml.safe_load(with_catalog(text, catalog)))
    missing = [m.id for m in cfg.metrics if m.periods not in cfg.period_sets]
    if missing:
        raise ValueError(f"metrics refer to unknown period sets: {missing}")
    return cfg


class Part(BaseModel):
    """One contributor: a related group on the same card, or an account, company or source behind a change."""

    name: str
    current_value: Decimal | None = None
    previous_value: Decimal | None = None

    @property
    def change(self) -> Decimal:
        return (self.current_value or Decimal(0)) - (self.previous_value or Decimal(0))


class Reason(BaseModel):
    by: str
    parts: list[Part]


class Fact(BaseModel):
    fact_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    metric_id: str
    domain: str
    metric_name: str  # business name incl. scope and group, e.g. "Reconciliations not finalized: Cars USA Shipping, LLC"
    scope: str | None = None
    group: str | None = None
    period_label: str | None = None
    comparison_label: str | None = None
    current_value: Decimal | None = None
    previous_value: Decimal | None = None
    change_abs: Decimal | None = None
    change_pct: Decimal | None = None
    source_tables: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    unit: str = ""
    assessment: str = ""  # better | worse, only when the metric says which direction is good
    unfinished: bool = False  # the period has not ended, so it is not compared
    parts: list[Part] = Field(default_factory=list)  # other groups of the same metric that are told on this card
    reasons: list[Reason] = Field(default_factory=list)
    periods: dict[str, Any] = Field(default_factory=dict, exclude=True)  # placeholder values for the driver queries
    selected: bool = False
    flagged: bool = False
    card_type: str = "status"  # key_change | status | highlight
    rank: int = 0


_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def sql_literal(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, Decimal)) or (isinstance(v, float) and v == v):
        return str(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return "'" + v.isoformat()[:10 if type(v) is dt.date else 19] + "'"
    return "'" + str(v).replace("'", "''") + "'"


def render(template: str, values: dict[str, Any]) -> str:
    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            raise KeyError(f"placeholder {{{key}}} has no value (period columns: {sorted(values)})")
        return sql_literal(values[key])

    return _PLACEHOLDER.sub(sub, template)


def _num(v: Any) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except Exception:
        return None


def _ended(row: dict[str, Any], today: dt.date) -> bool:
    """A period without a readable end date counts as ended."""
    end = str(row.get("period_end") or row.get("sort_key") or "")[:10]
    try:
        return dt.date.fromisoformat(end) < today
    except ValueError:
        return True


async def _periods(sql: str, deps: DataDeps, access: UserAccess, today: dt.date) -> dict[str | None, list[dict[str, Any]]]:
    """The newest two periods per scope that have ended: half a month always looks like a fall. A scope with no ended period gives
    its newest one alone, so nothing is compared."""
    res = await execute_guarded(sql, deps, access)
    by_scope: dict[str | None, list[dict[str, Any]]] = {}
    for rec in res.records():
        by_scope.setdefault(rec.get("scope"), []).append(rec)
    for scope, rows in by_scope.items():
        rows.sort(key=lambda r: str(r.get("sort_key") or ""), reverse=True)
        ended = [r for r in rows if _ended(r, today)]
        by_scope[scope] = ended[:2] or [{**rows[0], "_unfinished": True}]
    return by_scope


async def _values(sql: str, deps: DataDeps, access: UserAccess) -> tuple[dict[str | None, Decimal | None], list[str]]:
    res = await execute_guarded(sql, deps, access)
    out: dict[str | None, Decimal | None] = {}
    for rec in res.records():
        out[str(rec["grp"]) if "grp" in rec and rec["grp"] is not None else None] = _num(rec.get("value"))
    notes = [n for n in res.notes if "duplicate" in n.lower()]
    return out, notes


async def collect_facts(cfg: SummaryConfig, deps: DataDeps, access: UserAccess, domains: list[str] | None = None,
                        errors: list[str] | None = None, today: dt.date | None = None) -> list[Fact]:
    errors = errors if errors is not None else []
    facts: list[Fact] = []
    period_cache: dict[str, dict[str | None, list[dict[str, Any]]]] = {}
    for m in cfg.metrics:
        if domains and m.domain not in domains:
            continue
        try:
            if m.periods not in period_cache:
                period_cache[m.periods] = await _periods(cfg.period_sets[m.periods]["sql"], deps, access, today or dt.date.today())
            if not period_cache[m.periods]:  # nothing to compare: not a quiet "complete" (the old cards would be replaced by nothing)
                raise ToolError("no periods with data (check the period query and the data)")
            for scope, rows in period_cache[m.periods].items():
                current, previous = rows[0], (rows[1] if len(rows) > 1 else None)
                cur_vals, notes = await _values(render(m.sql, current), deps, access)
                prev_vals: dict[str | None, Decimal | None] = {}
                if previous is not None:
                    prev_vals, more = await _values(render(m.sql, previous), deps, access)
                    notes += more
                for grp in dict.fromkeys([*cur_vals, *prev_vals]):
                    cur, prev = cur_vals.get(grp), prev_vals.get(grp) if previous is not None else None
                    if grp in cur_vals and cur is None:
                        continue  # no value for this period (e.g. SUM over no rows): no card instead of "not available"
                    if previous is not None and grp not in prev_vals:
                        prev = Decimal(0)  # the group did not exist in the previous period
                    name = m.name + (f": {grp}" if grp else "") + (f" ({scope})" if scope else "")
                    fact = Fact(metric_id=m.id, domain=m.domain, metric_name=name, scope=scope, group=grp,
                                period_label=str(current.get("label") or "") + (" (not finished)" if current.get("_unfinished") else ""),
                                unit=m.unit, unfinished=bool(current.get("_unfinished")), source_tables=m.tables,
                                comparison_label=f"vs {previous.get('label')}" if previous is not None else None,
                                current_value=cur if grp in cur_vals else Decimal(0), previous_value=prev,
                                notes=list(dict.fromkeys(notes)))
                    if fact.previous_value is not None and fact.current_value is not None:
                        fact.change_abs = fact.current_value - fact.previous_value
                        if fact.previous_value != 0:
                            fact.change_pct = (fact.change_abs / abs(fact.previous_value) * 100).quantize(Decimal("0.1"))
                        if m.better and fact.change_abs:
                            fact.assessment = "better" if (fact.change_abs < 0) == (m.better == "lower") else "worse"
                        fact.periods = {**current, **{f"prev_{k}": v for k, v in (previous or {}).items()}, "grp": grp}
                    facts.append(fact)
        except (ToolError, KeyError) as exc:  # one broken metric must not stop the run
            errors.append(f"{m.id}: {exc}")
    return facts


def importance(f: Fact, th: Thresholds) -> float:
    """Size and percentage together. Size = how many times the change passes `min_abs`, on a log scale, so a large amount counts but
    does not bury everything else; the percentage counts up to 100. 2 to 5 items is less important than 20% of millions."""
    size = math.log10(1 + float(abs(f.change_abs or 0)) / max(th.min_abs, 1e-9))
    pct = 100.0 if f.change_pct is None else min(float(abs(f.change_pct)), 100.0)
    return size * pct / 100


def _one_card_per_story(facts: list[Fact]) -> list[Fact]:
    """Groups of one metric and scope (each status, each source) are one story: the first one leads, the others go on its card."""
    leads: dict[tuple, Fact] = {}
    for f in facts:
        key = (f.metric_id, f.scope) if f.group is not None else (f.fact_id,)
        if key not in leads:
            leads[key] = f
        elif len(leads[key].parts) < 4:
            leads[key].parts.append(Part(name=f.group or "", current_value=f.current_value, previous_value=f.previous_value))
    return list(leads.values())


def _pick(facts: list[Fact], n: int, per_scope: int, taken: list[Fact]) -> list[Fact]:
    """The first n in order, at most `per_scope` about one scope unless places would stay empty."""
    count: dict[str | None, int] = {}
    for f in taken:
        count[f.scope] = count.get(f.scope, 0) + 1
    chosen, late = [], []
    for f in facts:
        if f.scope is None or count.get(f.scope, 0) < per_scope:
            count[f.scope] = count.get(f.scope, 0) + 1
            chosen.append(f)
        else:
            late.append(f)
    picked = {id(f) for f in (chosen + late)[:max(n, 0)]}
    return [f for f in facts if id(f) in picked]


def rank_and_select(facts: list[Fact], cfg: SummaryConfig) -> list[Fact]:
    """Key changes above the thresholds first, the most important one on top, then status facts to fill top_n per domain."""
    specs = {m.id: m for m in cfg.metrics}
    selected: list[Fact] = []
    for domain in dict.fromkeys(f.domain for f in facts):
        changes: list[tuple[float, Fact]] = []
        status: list[Fact] = []
        for f in (f for f in facts if f.domain == domain):
            th = cfg.thresholds(specs[f.metric_id])
            if f.change_abs is None:
                status.append(f)
                continue
            pct = abs(f.change_pct) if f.change_pct is not None else None
            if abs(f.change_abs) >= Decimal(str(th.min_abs)) and (pct is None or pct >= Decimal(str(th.min_change_pct))):
                f.card_type = "key_change"
                f.flagged = pct is not None and pct >= Decimal(str(th.flag_change_pct))
                changes.append((importance(f, th), f))
        ordered = [f for _, f in sorted(changes, key=lambda c: -c[0])]
        status.sort(key=lambda f: (f.metric_id, f.scope or "", -abs(f.current_value or 0)))
        top_n, per_scope = cfg.defaults.top_n, cfg.defaults.max_per_scope
        chosen = _pick(_one_card_per_story(ordered), top_n, per_scope, [])
        chosen += _pick(_one_card_per_story(status), top_n - len(chosen), per_scope, chosen)
        for rank, f in enumerate(chosen, 1):
            f.selected, f.rank = True, rank
            if f.card_type != "key_change":
                f.card_type = "status"
        selected += chosen
    return selected


# ---------------------------------------------------------------- reasons


async def find_reasons(f: Fact, spec: MetricSpec, deps: DataDeps, access: UserAccess) -> list[str]:
    """Fill f.reasons with who or what moved the figure. Returns the problems found: a missing reason never costs the card."""
    problems = []
    for d in spec.drivers:
        try:
            res = await execute_guarded(render(d.sql, f.periods), deps, access)
        except (ToolError, KeyError) as exc:
            problems.append(f"{spec.id}, reason by {d.by}: {exc}")
            continue
        parts = [Part(name=str(r.get("grp") or "").strip() or "no name", current_value=_num(r.get("value")), previous_value=_num(r.get("previous")))
                 for r in res.records()]
        if parts := sorted((p for p in parts if p.change), key=lambda p: -abs(p.change)):
            f.reasons.append(Reason(by=d.by, parts=parts))
    return problems


def show(v: Decimal | None) -> str:
    if v is None:
        return "n/a"
    q = v.quantize(Decimal("0.01")) if v != v.to_integral_value() else v.quantize(Decimal(1))
    return f"{q:,}"


def _moves(parts: list[Part]) -> str:
    return ", ".join(f"{p.name} ({'up' if p.change > 0 else 'down'} {show(abs(p.change))})" for p in parts)


def reasons_text(f: Fact) -> str:
    """The reasons in words, written by code from the query results: no model, so nothing to check."""
    out = []
    for r in f.reasons:
        total = f.change_abs or Decimal(0)
        same = [p for p in r.parts if (p.change > 0) == (total > 0)]
        other = [p for p in r.parts if (p.change > 0) != (total > 0)]
        if not same or not total:
            continue
        share = sum((p.change for p in same[:3]), Decimal(0)) / total * 100
        text = f"By {r.by}: {_moves(same[:3])}"
        if share < 30:
            text = f"Spread over many; the largest by {r.by}: {_moves(same[:3])}"
        elif share <= 100:
            text += f", together {share.quantize(Decimal(1))}% of the change"
        if other and abs(other[0].change) * 10 >= abs(total):  # worth a word from a tenth of the change
            text += f". Partly offset by {_moves(other[:1])}"
        out.append(text + ".")
    return " ".join(out)
