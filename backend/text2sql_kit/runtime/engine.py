"""What every ReAct engine shares, and how the installed engine is found.

An engine runs the loop "ask the model, run its tool calls, repeat" for one agent. Engines are separate modules
(text2sql_kit/engines/, one file each, or a package text2sql_engine_<name>), so nothing here imports one by
name: `select_engine` loads the package chosen by REACT_ENGINE. Each engine exports `ENGINE`, an
`Engine` with:
- `name`: its REACT_ENGINE value;
- `applies(extras, agent, llm)`: whether it can run this agent with this model (if not, the Python engine runs it);
- `run(**kwargs)`: takes the arguments of `engines.python_loop.run_loop` and returns a `LoopResult`;
- `contract`: the CONTRACT version it was written for.

Rules for an engine: run every tool through `execute_tool` (guardrails, SQL budget, deadline and tracing live there),
stop with one of the `StopReason`s, never return an empty answer (`fallback_partial`), and before accepting the finish
tool ask `finish_correction` (the Anthropic SDK engine does not do this yet).
The Python engine is always needed: it is the default and the others hand over to it (`default_engine`).
"""
from __future__ import annotations

import asyncio
import importlib
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..config import engine_module
from ..llm.types import Message, ModelHandle, ToolCall, ToolSpec, Usage
from ..tracing.events import utcnow
from ..tracing.tracer import preview
from ..tracing.databricks import called_by
from . import envelope
from .size_guard import limits_for, trim_messages
from .tools import GuardrailRefusal, RunContext, Tool, ToolContext, ToolError

log = logging.getLogger(__name__)

TOOL_OUTPUT_CHARS = 20_000  # cap on what one tool result adds to the model context

StopReason = Literal["final", "finish_tool", "max_steps", "max_seconds", "model_error", "empty", "too_large", "max_budget", "max_llm_calls"]

REASON_TEXT = {
    "max_steps": "the step limit was reached",
    "max_seconds": "the time limit was reached",
    "model_error": "the language model could not be reached",
    "empty": "the model returned no answer",
    "too_large": "the request became too large to send to the model",
    "max_budget": "the cost limit was reached",
    "max_llm_calls": "the limit of model calls was reached",
}


class ToolCallRecord(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    step: int
    call_id: str
    name: str
    input: dict[str, Any]
    output: str  # what the model saw
    is_error: bool = False
    duration_ms: float = 0.0
    raw: Any = Field(default=None, exclude=True)  # the handler's Python return value, for callers


class LoopResult(BaseModel):
    status: Literal["final", "partial"]
    text: str
    data: dict[str, Any] | None = None  # input of the finish tool, when used
    stop_reason: StopReason
    fallback: bool = False  # True when a partial text was built in code, because the model could not be asked for one
    steps: int
    llm_calls: int
    usage: Usage = Field(default_factory=Usage)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    messages: list[Message] = Field(default_factory=list)


def _fit_list(value: dict[str, Any], key: str, limit: int) -> str:
    """The result with only as many whole entries of `value[key]` as fit, saying so. Notes and counts stay."""
    items = value[key]
    total = value.get("row_count", len(items)) if key == "rows" else len(items)

    def cut(n: int) -> str:
        out = {**value, key: items[:n]}
        if key == "rows":
            out["rows_shown"] = n
        out["cut"] = (f"Only the first {n} of {total} {key} fit here. Do not treat them as the complete result; "
                      "aggregate or filter in the query to see the rest.")
        return json.dumps(out, default=str, ensure_ascii=False)

    low, high = 0, len(items) - 1
    while low < high:
        mid = (low + high + 1) // 2
        low, high = (mid, high) if len(cut(mid)) <= limit else (low, mid - 1)
    text = cut(low)
    return text if len(text) <= limit else ""


def serialize_output(value: Any, limit: int = TOOL_OUTPUT_CHARS) -> str:
    """A tool result as text for the model. A large table is cut at whole rows, never in the middle of one."""
    if hasattr(value, "for_model"):
        value = value.for_model()
    if isinstance(value, str):
        text = value
    elif isinstance(value, BaseModel):
        text = value.model_dump_json()
    else:
        text = json.dumps(value, default=str, ensure_ascii=False)
    if len(text) <= limit:
        return text
    if isinstance(value, dict):
        for key in ("rows", "values"):
            if isinstance(value.get(key), list) and value[key]:
                fitted = _fit_list(value, key, limit)
                if fitted:
                    return fitted
    return text[:limit] + f"\n... [output truncated, {len(text) - limit} more characters]"


def fallback_partial(reason: str, messages: list[Message], records: list[ToolCallRecord]) -> str:
    """Deterministic partial answer when the model cannot be asked for one."""
    parts = [f"Partial answer: I stopped before finishing because {REASON_TEXT.get(reason, reason)}."]
    last_text = next((m.text for m in reversed(messages) if m.role == "assistant" and m.text), "")
    if last_text:
        parts.append(f"Progress so far: {last_text}")
    ok = [r.name for r in records if not r.is_error]
    failed = [r.name for r in records if r.is_error]
    if ok:
        parts.append(f"Completed steps: {', '.join(dict.fromkeys(ok))} ({len(ok)} call(s)).")
    if failed:
        parts.append(f"Steps that failed: {', '.join(dict.fromkeys(failed))}.")
    parts.append("Missing: a complete, checked answer to the request.")
    return " ".join(parts)


async def execute_tool(call: ToolCall, step_no: int, *, tool_map: dict[str, Tool], ctx: RunContext, agent: str) -> ToolCallRecord:
    """Run one tool call with the SQL budget, the run deadline and tracing; always returns a record (errors become
    readable output for the model). Every engine must run its tools through this."""
    clock = ctx.clock
    started = utcnow()
    t0 = clock()
    is_error = False
    raw: Any = None
    tool = tool_map.get(call.name)
    if tool is None:
        is_error = True
        output = f"Unknown tool '{call.name}'. Available tools: {', '.join(tool_map) or 'none'}."
    elif tool.counts_as_sql and ctx.counters.sql_calls >= ctx.budget.max_sql_calls:
        is_error = True
        output = (
            f"SQL call budget reached ({ctx.budget.max_sql_calls} queries for this question). "
            "Do not run more queries; answer with the results you already have and say what is missing."
        )
    else:
        if tool.counts_as_sql:
            ctx.counters.sql_calls += 1
        tctx = ToolContext(run=ctx, agent=agent, step=step_no, call_id=call.id)
        try:
            remaining = ctx.deadline - clock()
            with called_by(f"{agent}:{call.name}"):
                raw = await asyncio.wait_for(tool.handler(call.input, tctx), timeout=max(remaining, 0.001))
            output = serialize_output(raw, min(ctx.budget.max_data_chars, TOOL_OUTPUT_CHARS) if call.name in envelope.DATA_TOOLS else TOOL_OUTPUT_CHARS)
            if ctx.extras.get(envelope.SWITCH) and call.name in envelope.DATA_TOOLS:
                if envelope.reads_like_instruction(output):
                    from ..audit import log_decision  # imported here: audit itself uses the runtime

                    await log_decision(ctx, "data_check", "change", "instruction_in_data", f"a value from {call.name} reads like an instruction")
                output = envelope.wrap(call.name, output)
        except ToolError as exc:
            is_error, output = True, str(exc)
            if isinstance(exc, GuardrailRefusal):
                from ..audit import log_decision  # imported here: audit itself uses the runtime

                await log_decision(ctx, "data_check", "block", "data_access", str(exc))
        except (TimeoutError, asyncio.TimeoutError):
            is_error, output = True, f"Tool '{call.name}' did not finish within the time limit."
        except Exception as exc:  # unexpected tool failure becomes a readable error for the model
            log.exception("tool %s failed", call.name)
            is_error, output = True, f"Tool '{call.name}' failed: {type(exc).__name__}: {str(exc)[:300]}"
    record = ToolCallRecord(
        step=step_no, call_id=call.id, name=call.name, input=call.input, output=output,
        is_error=is_error, duration_ms=round((clock() - t0) * 1000, 1), raw=raw,
    )
    await ctx.tracer.emit(
        "tool_call", agent=agent, step=step_no, name=call.name, status="error" if is_error else "ok",
        started_at=started, ended_at=utcnow(),
        payload={"call_id": call.id, "input": preview(json.dumps(call.input, default=str), 2000),
                 "output": preview(output, 1000)},
    )
    return record


async def trim_if_large(llm: ModelHandle, system: str, messages: list[Message], specs: list[ToolSpec], ctx: RunContext,
                        agent: str, step: int, max_tokens: int = 0) -> bool:
    """Trim a large conversation in place before it is sent, and record what was removed."""
    started = utcnow()
    limits = limits_for(ctx.budget, llm.model, agent, max_tokens)
    trimmed = trim_messages(system, messages, specs, limits.trim, supersede=ctx.budget.supersede_same_query)
    if trimmed:
        await ctx.tracer.emit("tool_call", agent=agent, step=step, name="size_guard", started_at=started, ended_at=utcnow(),
                              payload={"input": llm.model, "output": trimmed.describe()})
    return bool(trimmed)


FINISH_CHECKS = "finish_checks"  # RunContext.extras: {agent name: check(data) -> what to correct, or None}
MAX_CORRECTIONS = 2


async def finish_correction(ctx: RunContext, agent: str, step: int, data: dict[str, Any]) -> str | None:
    """What the agent must correct before its result is accepted, or None. At most MAX_CORRECTIONS times per question: after
    that the result is taken as it is (the answer writer checks the numbers again)."""
    check = (ctx.extras.get(FINISH_CHECKS) or {}).get(agent)
    if check is None:
        return None
    used = ctx.extras.setdefault("finish_corrections", {})
    text = check(data)
    if not text or used.get(agent, 0) >= MAX_CORRECTIONS:
        return None
    used[agent] = used.get(agent, 0) + 1
    await ctx.tracer.emit("tool_call", agent=agent, step=step, name="finish_check", status="error",
                          payload={"input": preview(json.dumps(data, default=str), 1000), "output": preview(text, 500)})
    return text


CONTRACT = 1  # raise it when an engine written for the old contract would no longer work
DEFAULT_ENGINE = "own"
_missing: set[str] = set()


@dataclass(frozen=True)
class Engine:
    name: str
    applies: Callable[[dict[str, Any], str, ModelHandle], bool]
    run: Callable[..., Awaitable[LoopResult]]
    contract: int


def load_engine(name: str) -> Engine | None:
    """The engine of this REACT_ENGINE value, or None when its package is not installed. A package that is there but
    broken, or written for another contract, is an error: it must not be skipped silently."""
    module = engine_module(name)
    try:
        engine: Engine = importlib.import_module(module).ENGINE
    except ModuleNotFoundError as exc:
        if exc.name != module:
            raise
        return None
    if engine.contract != CONTRACT:
        raise RuntimeError(f"{module} was written for engine contract {engine.contract}, this core has {CONTRACT}: "
                           "install matching versions")
    return engine


def default_engine() -> Engine:
    engine = load_engine(DEFAULT_ENGINE)
    if engine is None:
        raise RuntimeError(f"{engine_module(DEFAULT_ENGINE)} is not installed: the chatbot always needs the Python engine")
    return engine


def select_engine(extras: dict[str, Any], agent: str, llm: ModelHandle) -> Engine:
    """The engine that runs this agent: the one chosen by REACT_ENGINE when it is installed and fits, else the Python one."""
    name = str(extras.get("react_engine") or DEFAULT_ENGINE)
    if name != DEFAULT_ENGINE:
        engine = load_engine(name)
        if engine is None:
            if name not in _missing:
                _missing.add(name)
                log.warning("REACT_ENGINE=%s but %s is not installed: using the Python engine", name, engine_module(name))
        elif engine.applies(extras, agent, llm):
            return engine
    return default_engine()
