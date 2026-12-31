"""The ReAct loop: model call -> tool calls (parallel when safe) -> append results -> repeat.

Stops on a final answer (no tool calls), on the optional finish tool, or on a budget:
max steps (model calls), the run deadline (seconds), a request too large to send, or a model error. A budget stop
always returns a partial answer that says what is missing; never an empty one. The SQL-call budget is enforced per
tool call: an over-budget SQL tool call gets an error result telling the model to answer with what it has.
Before each model call, old content that is safe to lose is trimmed from a large conversation (size_guard.py).
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from text2sql_kit.llm.types import (LLMError, LLMResult, Message, ModelHandle, TextBlock, ToolCall, ToolResultBlock,
                                      ToolSpec, Usage)
from text2sql_kit.runtime.engine import (Engine, REASON_TEXT, LoopResult, StopReason, ToolCallRecord, execute_tool,
                                           fallback_partial, finish_correction, trim_if_large)
from text2sql_kit.runtime.llm_call import traced_complete
from text2sql_kit.runtime.size_guard import RequestTooLarge
from text2sql_kit.runtime.tools import RunContext, Tool
from text2sql_kit.tracing.tracer import preview

LAST_STEP_NOTE = ("This is your last step: do not call any other tool. Call {tool} now with what you have, and say what "
                  "is missing.")
FINAL_SUMMARY_MIN_SECONDS = 10.0  # time needed to ask the model for a partial answer after a step-budget stop


async def run_loop(
    *,
    llm: ModelHandle,
    system: str,
    messages: list[Message],
    tools: list[Tool],
    ctx: RunContext,
    agent: str,
    max_steps: int,
    max_tokens: int = 4096,
    temperature: float = 0.0,
    finish_tool: ToolSpec | None = None,
    retry_attempts: int = 4,
    retry_base_delay: float = 1.0,
    initial: LLMResult | None = None,
) -> LoopResult:
    """`initial`: a model result already obtained for step 1 (e.g. the supervisor's classification call);
    the loop continues from it instead of calling the model again. `messages` must not yet contain it."""
    tool_map = {t.name: t for t in tools}
    specs = [t.spec for t in tools] + ([finish_tool] if finish_tool else [])
    records: list[ToolCallRecord] = []
    usage = Usage()
    llm_calls = 0
    step = 0
    clock = ctx.clock
    pending_initial = initial

    async def call_model(msgs: list[Message], step_no: int) -> LLMResult:
        nonlocal usage, llm_calls, pending_initial
        if pending_initial is not None:
            result, pending_initial = pending_initial, None
            llm_calls += 1  # counted and traced by whoever made the call
            usage = usage + result.usage
            return result
        result = await traced_complete(
            llm, ctx, agent=agent, step=step_no, system=system, messages=msgs, tools=specs,
            max_tokens=max_tokens, temperature=temperature, retry_attempts=retry_attempts, retry_base_delay=retry_base_delay,
        )
        llm_calls += 1
        usage = usage + result.usage
        return result

    def done(status: str, text: str, reason: StopReason, data: dict[str, Any] | None = None,
             fallback: bool = False) -> LoopResult:
        return LoopResult(
            status=status,  # type: ignore[arg-type]
            text=text, data=data, stop_reason=reason, steps=step, llm_calls=llm_calls, fallback=fallback,
            usage=usage, tool_calls=records, messages=messages,
        )

    async def partial(reason: StopReason) -> LoopResult:
        await ctx.tracer.emit("budget_stop", agent=agent, step=step, payload={"reason": reason})
        text = ""
        # After a step-limit or call-limit stop, ask the model once (tools still listed, but not executed) to write the partial.
        if reason in ("max_steps", "max_llm_calls", "empty") and ctx.deadline - clock() > FINAL_SUMMARY_MIN_SECONDS:
            note = (
                f"STOP: {REASON_TEXT[reason]}. Do not call any more tools. Using only the tool results above, "
                "write your best partial answer now. Say clearly what you found and what is still missing. "
                "Do not invent numbers."
            )
            msgs = list(messages)
            if msgs and msgs[-1].role == "user":
                msgs[-1] = Message(role="user", content=[*msgs[-1].content, TextBlock(text=note)])
            else:
                msgs.append(Message.user(note))
            try:
                result = await call_model(msgs, step + 1)
                text = result.text
            except (LLMError, TimeoutError, asyncio.TimeoutError):
                text = ""
        if text:
            return done("partial", text, reason)
        return done("partial", fallback_partial(reason, messages, records), reason, fallback=True)

    async def run_one(call: ToolCall, step_no: int) -> ToolCallRecord:
        return await execute_tool(call, step_no, tool_map=tool_map, ctx=ctx, agent=agent)

    async def run_tools(calls: list[ToolCall], step_no: int) -> list[ToolCallRecord]:
        results: dict[str, ToolCallRecord] = {}
        parallel = [c for c in calls if c.name not in tool_map or tool_map[c.name].parallel_safe]
        serial = [c for c in calls if c not in parallel]
        if parallel:
            for rec in await asyncio.gather(*(run_one(c, step_no) for c in parallel)):
                results[rec.call_id] = rec
        for c in serial:
            results[c.id] = await run_one(c, step_no)
        return [results[c.id] for c in calls]  # results go back in call order

    while True:
        if step >= max_steps:
            return await partial("max_steps")
        if ctx.deadline - clock() <= 0:
            return await partial("max_seconds")
        if pending_initial is None and ctx.out_of_calls():
            return await partial("max_llm_calls")
        step += 1
        if finish_tool and step == max_steps > 1 and messages and messages[-1].role == "user":
            note = TextBlock(text=LAST_STEP_NOTE.format(tool=finish_tool.name))
            messages[-1] = Message(role="user", content=[*messages[-1].content, note])
        if pending_initial is None:
            await trim_if_large(llm, system, messages, specs, ctx, agent, step, max_tokens)
        try:
            result = await call_model(messages, step)
        except (TimeoutError, asyncio.TimeoutError):
            return await partial("max_seconds")
        except RequestTooLarge:
            return await partial("too_large")
        except LLMError:
            return await partial("model_error")
        messages.append(result.to_message())

        if not result.tool_calls:
            if result.text:
                return done("final", result.text, "final")
            return await partial("empty")

        if finish_tool:
            finish = next((c for c in result.tool_calls if c.name == finish_tool.name), None)
            if finish is not None:
                data = dict(finish.input)
                wrong = await finish_correction(ctx, agent, step, data) if step < max_steps else None
                if wrong:  # not accepted: the model gets the reason and goes on
                    others = await run_tools([c for c in result.tool_calls if c is not finish], step)
                    records.extend(others)
                    done_ = {r.call_id: ToolResultBlock(tool_use_id=r.call_id, content=r.output, is_error=r.is_error) for r in others}
                    messages.append(Message(role="user", content=[
                        done_.get(c.id) or ToolResultBlock(tool_use_id=c.id, content=wrong, is_error=True)
                        for c in result.tool_calls]))
                    continue
                text = str(data.get("answer") or data.get("summary") or result.text or "")
                await ctx.tracer.emit("tool_call", agent=agent, step=step, name=finish.name,
                                      payload={"call_id": finish.id, "input": preview(json.dumps(data, default=str), 2000)})
                return done("final", text, "finish_tool", data)

        step_records = await run_tools(result.tool_calls, step)
        records.extend(step_records)
        messages.append(
            Message(
                role="user",
                content=[ToolResultBlock(tool_use_id=r.call_id, content=r.output, is_error=r.is_error) for r in step_records],
            )
        )


ENGINE = Engine(name="own", applies=lambda extras, agent, llm: True, run=run_loop, contract=1)
