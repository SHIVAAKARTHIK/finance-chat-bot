"""Decisions of the checks as trace events (agent "guardrails", step name = the check). Removed content is never recorded."""
from __future__ import annotations

from typing import Literal

from .runtime.tools import RunContext
from .tracing.events import utcnow

Decision = Literal["allow", "block", "change", "error"]
REASON_CHARS = 500


def short_reason(text: str) -> str:
    return " ".join((text or "").split())[:REASON_CHARS] or "no reason given"


async def log_decision(ctx: RunContext, check: str, decision: Decision, rule: str, reason: str) -> None:
    reason = short_reason(reason)
    now = utcnow()
    await ctx.tracer.emit(
        "tool_call", agent="guardrails", step=0, name=check, status="error" if decision == "error" else "ok",
        started_at=now, ended_at=now,
        payload={"decision": decision, "rule": rule, "reason": reason, "output": f"{decision}: {rule} - {reason}"})
