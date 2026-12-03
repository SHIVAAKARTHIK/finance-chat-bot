"""One traced, retried, deadline-bounded model call. Used by the ReAct loop, the fast path and the orchestrator,
so every LLM call is counted (Counters.llm_calls) and becomes an `llm_call` trace event."""
from __future__ import annotations

import asyncio

from ..llm.types import LLMError, LLMResult, Message, ModelHandle, ToolSpec
from ..tracing.events import utcnow
from ..tracing.tracer import preview
from .retry import call_with_retry
from .size_guard import RequestTooLarge, estimate_tokens
from .tools import RunContext

FIRST_ATTEMPT_SHARE = 0.6  # of the time left, at most, for a model that has a backup


async def traced_complete(
    llm: ModelHandle,
    ctx: RunContext,
    *,
    agent: str,
    step: int,
    system: str,
    messages: list[Message],
    tools: list[ToolSpec],
    max_tokens: int = 4096,
    temperature: float = 0.0,
    retry_attempts: int = 4,
    retry_base_delay: float = 1.0,
) -> LLMResult:
    """Raises LLMError (provider failure after retries, or RequestTooLarge) or TimeoutError (run deadline reached).

    A model with a backup is tried once with a short time limit; if it fails or stays silent, the backup is called. The
    failed attempt is traced like any other model call, so it is visible in the logs.
    """
    started = utcnow()
    limit = ctx.budget.max_request_tokens
    size = estimate_tokens(system, messages, tools) if limit > 0 else 0
    if size > limit > 0:
        refusal = RequestTooLarge(size, limit)
        await ctx.tracer.emit("tool_call", agent=agent, step=step, name="size_guard", status="error", started_at=started,
                              ended_at=utcnow(), payload={"input": llm.model, "output": f"not sent: {refusal}"})
        raise refusal
    request = (system, messages, tools, max_tokens, temperature)
    if llm.backup is not None and llm.attempt_timeout:
        remaining = ctx.deadline - ctx.clock()
        # never use up the whole time that is left: the backup needs its share
        first = min(llm.attempt_timeout, remaining * FIRST_ATTEMPT_SHARE)
        try:
            return await _call(llm, ctx, agent, step, request, seconds=first, attempts=1, base_delay=retry_base_delay)
        except (LLMError, TimeoutError, asyncio.TimeoutError):
            if ctx.deadline - ctx.clock() <= 0:
                raise
        llm = llm.backup
    return await _call(llm, ctx, agent, step, request, seconds=ctx.deadline - ctx.clock(), attempts=retry_attempts,
                       base_delay=retry_base_delay)


async def _call(llm: ModelHandle, ctx: RunContext, agent: str, step: int, request: tuple, *, seconds: float,
                attempts: int, base_delay: float) -> LLMResult:
    """One model with its retries, ended after `seconds` at the latest."""
    system, messages, tools, max_tokens, temperature = request
    started = utcnow()
    retries: list[str] = []

    def on_retry(attempt: int, error: LLMError, delay: float) -> None:
        why = "timed out" if error.timed_out else str(error)
        retries.append(f"attempt {attempt} {preview(why, 200)}; tried again after {delay:.1f} s")

    try:
        result = await asyncio.wait_for(
            call_with_retry(
                lambda: llm.complete(system, messages, tools, max_tokens, temperature),
                attempts=attempts,
                base_delay=base_delay,
                deadline=ctx.deadline,
                clock=ctx.clock,
                on_retry=on_retry,
            ),
            timeout=max(seconds, 0.001),
        )
    except (LLMError, TimeoutError, asyncio.TimeoutError) as exc:
        error = str(exc) or f"{type(exc).__name__}: no reply within {seconds:.0f} s"
        await _log_retries(ctx, llm, agent, step, retries)
        await ctx.tracer.emit(
            "llm_call", agent=agent, step=step, name=llm.model, status="error", started_at=started, ended_at=utcnow(),
            payload={"error": preview(error, 500)},
        )
        raise
    await _log_retries(ctx, llm, agent, step, retries)
    ctx.counters.add_llm_call(result.usage, llm.model)
    await ctx.tracer.emit(
        "llm_call", agent=agent, step=step, name=llm.model, started_at=started, ended_at=utcnow(),
        input_tokens=result.usage.input_tokens, output_tokens=result.usage.output_tokens,
        cache_read_tokens=result.usage.cache_read_tokens, cache_write_tokens=result.usage.cache_write_tokens,
        payload={"stop_reason": result.stop_reason, "text": preview(result.text, 500), "tool_calls": [c.name for c in result.tool_calls]},
    )
    return result


async def _log_retries(ctx: RunContext, llm: ModelHandle, agent: str, step: int, retries: list[str]) -> None:
    """A retried call used to look like one slow call: record each retry."""
    for note in retries:
        now = utcnow()
        await ctx.tracer.emit("tool_call", agent=agent, step=step, name="llm_retry", status="error", started_at=now,
                              ended_at=now, payload={"input": llm.model, "output": note})
