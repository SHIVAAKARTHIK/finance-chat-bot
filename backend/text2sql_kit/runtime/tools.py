"""Tool and run-context types shared by the loop and agents."""
from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from typing import Any, Awaitable, Callable

from pydantic import BaseModel

from ..config import KitSettings as Settings
from ..llm.types import ToolSpec, Usage
from ..tracing.tracer import Tracer


class Budget(BaseModel):
    max_steps: int = 15
    max_seconds: float = 300.0
    max_sql_calls: int = 10
    trim_request_tokens: int = 70_000  # see runtime/size_guard.py; 0 = no limit
    max_request_tokens: int = 120_000
    max_llm_calls: int = 0  # for all agents together; 0 = no limit
    max_data_chars: int = 20_000  # of one query result
    # what the model itself can take, see size_guard.limits_for
    model_context_limit: int = 0
    model_context_limits: dict[str, int] = {}
    response_token_reserve: int = 0
    context_warning_threshold: float = 0.8
    context_critical_threshold: float = 0.95
    agent_input_budgets: dict[str, int] = {}
    supersede_same_query: bool = False

    @classmethod
    def from_settings(cls, s: Settings) -> "Budget":
        return cls(max_steps=s.agent_max_steps, max_seconds=s.agent_max_seconds, max_sql_calls=s.agent_max_sql_calls,
                   trim_request_tokens=s.request_trim_tokens, max_request_tokens=s.request_max_tokens,
                   max_llm_calls=s.agent_max_llm_calls, max_data_chars=s.data_result_chars,
                   model_context_limit=s.model_context_limit, model_context_limits=s.model_context_limits,
                   response_token_reserve=s.response_token_reserve, context_warning_threshold=s.context_warning_threshold,
                   context_critical_threshold=s.context_critical_threshold, agent_input_budgets=s.agent_input_budgets,
                   supersede_same_query=s.supersede_by_signature_enabled)


@dataclass
class Counters:
    """Shared by every agent working on one question (nested agents count against the same SQL budget)."""

    sql_calls: int = 0
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0
    models: list[str] = field(default_factory=list)

    def add_llm_call(self, usage: Usage, model: str) -> None:
        self.llm_calls += 1
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.cache_read_tokens += usage.cache_read_tokens
        self.cache_write_tokens += usage.cache_write_tokens
        self.reasoning_tokens += usage.reasoning_tokens
        if model not in self.models:
            self.models.append(model)


@dataclass
class RunContext:
    """Per-question context passed down to every agent and tool."""

    tracer: Tracer
    budget: Budget = field(default_factory=Budget)
    deadline: float = 0.0  # time.monotonic() value; 0 means "set from budget at first use"
    counters: Counters = field(default_factory=Counters)
    user: Any = None  # resolved user/role (task 03)
    extras: dict[str, Any] = field(default_factory=dict)
    clock: Callable[[], float] = time.monotonic

    def __post_init__(self) -> None:
        if not self.deadline:
            self.deadline = self.clock() + self.budget.max_seconds

    @property
    def run_id(self) -> str:
        return self.tracer.run_id

    def out_of_calls(self) -> bool:
        return 0 < self.budget.max_llm_calls <= self.counters.llm_calls

    def remaining(self) -> float:
        return self.deadline - self.clock()

    def child(self, max_seconds: float | None = None) -> "RunContext":
        """Same tracer, counters, user and deadline; optionally a tighter deadline for a sub-agent."""
        deadline = self.deadline
        if max_seconds is not None:
            deadline = min(deadline, self.clock() + max_seconds)
        return replace(self, deadline=deadline)


@dataclass
class ToolContext:
    run: RunContext
    agent: str
    step: int
    call_id: str


class ToolError(Exception):
    """Raise from a tool handler for a plain, fixable message the model should read (guardrail refusals etc.)."""


class GuardrailRefusal(ToolError):
    """A data guardrail refused (read-only, allowed tables, business area, personal data, no access): audited."""


class PersonalDataRefusal(GuardrailRefusal):
    """The question needs personal data (names, emails of people) that the user's role may not see."""


PII_REFUSED_KEY = "personal_data_refused"  # RunContext.extras: True once a query was refused for personal data


ToolHandler = Callable[[dict[str, Any], ToolContext], Awaitable[Any]]


@dataclass
class Tool:
    spec: ToolSpec
    handler: ToolHandler
    counts_as_sql: bool = False  # counted against Budget.max_sql_calls before it runs
    parallel_safe: bool = True  # may run concurrently with other calls from the same model turn

    @property
    def name(self) -> str:
        return self.spec.name


def tool(
    name: str,
    description: str,
    input_schema: dict[str, Any],
    *,
    counts_as_sql: bool = False,
    parallel_safe: bool = True,
) -> Callable[[ToolHandler], Tool]:
    """Decorator: turn an async handler(args, ctx) into a Tool."""

    def wrap(fn: ToolHandler) -> Tool:
        spec = ToolSpec(name=name, description=description, input_schema=input_schema)
        return Tool(spec=spec, handler=fn, counts_as_sql=counts_as_sql, parallel_safe=parallel_safe)

    return wrap
