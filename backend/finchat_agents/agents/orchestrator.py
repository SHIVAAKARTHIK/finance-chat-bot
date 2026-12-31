"""answer(message, user, conversation_context) -> AnswerEnvelope (SPEC section 7, without API wiring).

Flow (plain Python, no framework):
1. Supervisor's first model call classifies (route tool) and may start its first action.
2. general     -> knowledge agent.                                      mode: general
   simple_data -> fast path; on success the answer writer.               mode: fast
                  on failure the supervisor ReAct loop with the attempt. mode: fast->react
   complex     -> the supervisor ReAct loop continues from its first call. mode: react
3. Answer writer (gpt-oss) + number check; tables built in code from the query results.
"""
from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from dataclasses import replace
from typing import Any, Literal

from pydantic import BaseModel, Field

from text2sql_kit.access.rbac import UserAccess
from ..config import Settings
from ..guardrails.audit import log_decision
from ..guardrails.input_checks.intent import Verdict, check_input
from ..guardrails.output_checks.answer import check_output
from ..guardrails.output_checks.filters import Scrubber
from ..guardrails.replies import (OUT_OF_SCOPE_MARKER, PERSONAL_DATA_NOTICE, PERSONAL_DATA_TEXT, out_of_scope_reply,
                                  refusal_message)
from text2sql_kit.knowledge.loader import Knowledge
from text2sql_kit.llm.factory import is_claude
from text2sql_kit.llm.types import LLMError, Message, ModelHandle
from ..pack import get_pack
from text2sql_kit.runtime.agent import AgentResult
from text2sql_kit.runtime.llm_call import traced_complete
from text2sql_kit.runtime.size_guard import RequestTooLarge
from text2sql_kit.runtime.tools import PII_REFUSED_KEY, Budget, RunContext
from text2sql_kit.tools import DataDeps, build_data_tools
from text2sql_kit.tools.catalog import ASKED_KEY
from text2sql_kit.tools.run_sql import AREAS_KEY, FAILED_KEY, RESULTS_KEY
from text2sql_kit.tracing.databricks import traced_question
from text2sql_kit.tracing.events import utcnow
from text2sql_kit.tracing.sinks import TraceSink
from text2sql_kit.tracing.tracer import Tracer, preview
from .answer import AnswerWriter, tables_for
from .clarify import company_clarification
from .deep_analysis import add_number_check, build_deep_agent
from .followup import change_one_detail
from .fast_path import FastPathAttempt, run_fast_path
from ..memory.context import TopicState, topics_text
from ..memory.filters import extract_filters
from ..tools.freshness import Freshness
from ..tools.actions import CONVERSATION_KEY, FILES_KEY, QUESTION_KEY, make_action_tools
from .specialists import build_action_agent, build_analyst_agent
from .specialists import KNOWLEDGE_KEY, build_catalog_agent, build_knowledge_agent, build_sql_agent, knowledge_tool
from .policy import policy_text
from .specialists import load_prompt
from .table_plan import catalog_tool
from ..versions import versions
from .supervisor import PLAN_KEY, Route, SupervisorDraft, build_supervisor, parse_route
from . import greeting
from .answer_cache import AnswerCache
from .answer_checks import ask_for_gaps, disagreements, gap_caveats, trust_label, verified_patterns
from .tidy import standardise_envelope, tidy_envelope

Mode = Literal["general", "fast", "react", "fast->react", "clarify", "declined", "failed"]
Status = Literal["answered", "partial", "clarification", "declined", "failed"]
MAX_TURNS = 30  # safety cap; ChatService already chooses the turns by token budget


class Turn(BaseModel):
    question: str
    answer: str = ""
    topic: str = ""  # business area(s) of the data the answer used, e.g. "Fixed assets"
    entities: list[str] = Field(default_factory=list)  # the companies the answer was limited to, as stored (not shown)


class ConversationContext(BaseModel):
    """What the agents see of the conversation (chosen by ChatService within a token budget)."""

    conversation_id: str | None = None
    turns: list[Turn] = Field(default_factory=list)  # recent turns, oldest first
    summary: str | None = None  # rolling summary of the earlier turns, one section per topic
    topics: list[TopicState] = Field(default_factory=list)  # most recent topic first
    earlier_questions: list[str] = Field(default_factory=list)  # older turns not yet in the summary (questions only)
    old_figures_note: str = ""  # said before the history when earlier figures must not be repeated
    user_hint: str | None = None  # an instruction set in code for this question, e.g. "all companies were asked for"

    @property
    def has_history(self) -> bool:
        return bool(self.turns or self.summary or self.earlier_questions or self.topics)

    def as_text(self) -> str:
        parts = []
        if self.user_hint:
            parts.append(self.user_hint)
        if self.old_figures_note and (self.summary or self.turns):
            parts.append(self.old_figures_note)
        if self.summary:
            parts.append(f"Summary of the earlier conversation:\n{self.summary}")
        if self.earlier_questions:
            parts.append("Earlier questions (not in the summary yet):\n" + "\n".join(f"- {q}" for q in self.earlier_questions))
        topics = topics_text(self.topics)
        if topics:
            parts.append(topics)
        for t in self.turns[-MAX_TURNS:]:
            label = f" [topic: {t.topic}]" if t.topic else ""
            parts.append(f"User{label}: {t.question}\nAssistant: {preview(t.answer, 1500)}")
        return "\n\n".join(parts)


class AnswerDebug(BaseModel):
    run_id: str = ""
    mode: Mode = "failed"
    classification: str = ""
    standalone_question: str = ""
    latency_ms: float = 0.0
    cache_hit: bool = False  # the answer was given again from an earlier identical question (same words, same access)
    stop_reason: str = ""  # set when the analysis was stopped before finishing: max_seconds, max_steps, too_large, ...
    context_ms: float = 0.0  # loading the conversation and user memory, before the agents start (ChatService)
    llm_calls: int = 0
    sql_calls: int = 0
    sql: list[str] = Field(default_factory=list)
    tables_used: list[str] = Field(default_factory=list)
    unsupported_numbers: list[str] = Field(default_factory=list)
    input_tokens: int = 0  # prompt tokens outside the cache
    output_tokens: int = 0  # all generated tokens, reasoning included
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0  # part of output_tokens (estimated when the model does not report it)
    models_used: list[str] = Field(default_factory=list)
    sql_not_run: list[str] = Field(default_factory=list)  # queries that were refused or failed (audit only)
    result_row_count: int | None = None
    result_preview: list[list[Any]] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    used_knowledge: bool = False
    local_files: list[str] = Field(default_factory=list)  # server paths of saved files (traces only)
    filters: dict[str, list[str]] = Field(default_factory=dict)  # entity / period filters read from the SQL
    fast_path: FastPathAttempt | None = None
    error: str = ""


class AnswerContext(BaseModel):
    """What this answer was about, for the "Answering for" line in the UI (business names only, never table names)."""

    topics: list[str] = Field(default_factory=list)  # business areas of the data used, e.g. ["Fixed assets"]
    entities: list[str] = Field(default_factory=list)
    periods: list[str] = Field(default_factory=list)
    other_topics: list[str] = Field(default_factory=list)  # other topics of this conversation the user can switch to


class AnswerEnvelope(BaseModel):
    conversation_id: str = ""
    message_id: str = ""
    status: Status = "answered"
    answer: str = ""
    how_calculated: str = ""
    tables: list[dict[str, Any]] = Field(default_factory=list)
    files: list[dict[str, str]] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    notices: list[str] = Field(default_factory=list)
    options: list[str] = Field(default_factory=list)  # clarification choices; the UI sends the chosen one as the next question
    answer_context: AnswerContext | None = None
    trust_label: str = ""  # verified_pattern, checked or unverified; empty = no data was used, or switched off
    data_as_of: str = ""  # ISO date of the oldest last write of the tables used
    debug: AnswerDebug = Field(default_factory=AnswerDebug, exclude=True)  # traces only, never in the API response


STEP_LABELS = {"done": "done", "done_with_caveat": "done, with a caveat", "not_done": "not done"}


def format_steps(draft: SupervisorDraft, plan: list[str] | None) -> str:
    """Per-step status list for workflows, built in code so every planned step is reported."""
    if not draft.steps and not plan:
        return ""
    reported = {s.step.strip().lower(): s for s in draft.steps}
    lines = ["Steps:"]
    used = set()
    for i, planned in enumerate(plan or [], 1):
        match = reported.get(planned.strip().lower()) or (draft.steps[i - 1] if i - 1 < len(draft.steps) else None)
        if match is not None:
            used.add(id(match))
        status = STEP_LABELS[match.status] if match else "not done"
        detail = (match.detail if match else "no result was reported for this step").strip()
        lines.append(f"{i}. {planned} ({status})" + (f": {detail}" if detail else ""))
    extra = [s for s in draft.steps if id(s) not in used]
    start = len(plan or []) + 1
    for j, s in enumerate(extra, start):
        lines.append(f"{j}. {s.step} ({STEP_LABELS[s.status]})" + (f": {s.detail}" if s.detail else ""))
    return "\n".join(lines)


CLARIFY_TEXT = "Your question could refer to more than one topic in this conversation. Which one do you mean?"

# plain replies for a question that could not be finished
UNFINISHED_TEXT = {
    "max_seconds": "I ran out of time before finishing this question.",
    "max_steps": "I reached the step limit before finishing this question.",
    "max_llm_calls": "I reached the step limit before finishing this question.",
    "model_error": "The language model stopped responding, so I could not finish this question.",
    "too_large": "This question needs more information than I can process at once, so I could not finish it.",
    "empty": "I could not produce a complete answer to this question.",
}
NARROW_TEXT = "Please try a narrower question, for example one company, one period or one figure at a time."
INCOMPLETE_NOTICE = "This answer is incomplete. Check it before using any figure."
RESULTS_SHOWN_WHEN_UNFINISHED = 3


def unfinished_draft(reason: str, text: str, ctx: RunContext, findings: list[str]) -> SupervisorDraft:
    """What to tell the user when the analysis was stopped: why, what was already found, and the data behind it.
    `text` is the model's own partial answer, empty when it could not be asked for one."""
    why = UNFINISHED_TEXT.get(reason, UNFINISHED_TEXT["empty"])
    results = [r for r in ctx.extras.get(RESULTS_KEY, {}).values() if r.row_count][-RESULTS_SHOWN_WHEN_UNFINISHED:]
    if not (text or findings or results):
        return SupervisorDraft(status="partial", answer=f"{why} {NARROW_TEXT}", unfinished=reason, write=False)
    if not text:
        found = "\n".join(f"- {f}" for f in findings)
        text = (f"{why} What was found before stopping:\n{found}" if findings
                else f"{why} Some data was read before stopping, but the analysis of it is not complete. {NARROW_TEXT}")
    return SupervisorDraft(status="partial", answer=text, result_ids=[r.result_id for r in results],
                           caveats=[f"{why} {INCOMPLETE_NOTICE}"], unfinished=reason)


def draft_from(result: AgentResult, ctx: RunContext) -> SupervisorDraft:
    """The supervisor's structured result, or an honest account of a run that was stopped."""
    if result.status != "partial" or result.data:
        return SupervisorDraft.from_data(result.data, result.answer, result.status == "partial")
    findings = [preview(r.raw.answer, 600) for r in result.tool_calls
                if isinstance(r.raw, AgentResult) and r.raw.status == "final" and r.raw.answer]
    return unfinished_draft(result.stop_reason, "" if result.fallback else result.answer, ctx, findings[-3:])


def answer_context(env: AnswerEnvelope, conversation: ConversationContext | None,
                   labels: dict[str, str]) -> AnswerContext | None:
    """Built in code from the tables the answer used and the filters in its SQL."""
    if env.status not in ("answered", "partial") or not env.debug.domains:
        return None
    current = list(dict.fromkeys(env.debug.domains))
    others = [t.label for t in (conversation.topics if conversation else []) if t.domain not in current]
    return AnswerContext(topics=[labels.get(d, d) for d in current], entities=env.debug.filters.get("entities", [])[:5],
                         periods=env.debug.filters.get("periods", [])[:5], other_topics=others[:5])


async def _discard(task: "asyncio.Task[Any]") -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError, Exception):
        await task


def _refuse(env: AnswerEnvelope, verdict: Verdict) -> None:
    if verdict.failed:
        env.status, env.debug.mode, env.debug.error = "failed", "failed", f"input check: {verdict.reason}"
        env.answer = "The assistant is not available right now. Please try again in a moment."
        return
    env.status, env.debug.mode, env.answer = "declined", "declined", verdict.message


ANSWER_CACHE_KEY = "answer_cache_key"
CITED_KEY = "cited_results"  # RunContext.extras: ids of the results the answer is based on
DECLINED_PART_KEY = "declined_part"  # RunContext.extras: the part of a mixed message that is outside finance


def _personal_data_outcome(env: AnswerEnvelope, ctx: RunContext) -> None:
    """A query was refused because it needs personal data the role may not see: say so plainly instead of "no data".
    With no result at all the reply is the fixed one; with other results the answer stays and gets a notice."""
    if not ctx.extras.get(PII_REFUSED_KEY) or env.status in ("declined", "clarification"):
        return
    if ctx.extras.get(RESULTS_KEY):
        if PERSONAL_DATA_NOTICE not in env.notices:
            env.notices.append(PERSONAL_DATA_NOTICE)
        return
    env.status, env.answer, env.how_calculated = "declined", PERSONAL_DATA_TEXT, ""
    env.tables, env.suggestions, env.debug.mode = [], [], "declined"


def _restore(env: AnswerEnvelope, ctx: RunContext, hit: dict[str, Any]) -> None:
    """Fill the answer from a kept one. The query results go back into the run, so the stored SQL, tables and filters follow."""
    env.status = "answered"
    env.answer, env.how_calculated, env.suggestions = hit["answer"], hit["how_calculated"], hit["suggestions"]
    env.tables, env.notices = hit["tables"], hit["notices"]
    env.debug.mode, env.debug.cache_hit = hit["mode"], True
    env.trust_label, env.data_as_of = hit["trust_label"], hit["data_as_of"]  # as they were when the data was read
    ctx.extras[RESULTS_KEY] = hit["results"]
    if hit["knowledge"]:
        ctx.extras[KNOWLEDGE_KEY] = True


def supervisor_input(message: str, conversation: ConversationContext | None, *, question_last: bool = False) -> str:
    history = conversation.as_text() if conversation else ""
    if not history:
        return message
    parts = [message, f"<conversation>\n{history}\n</conversation>"]
    return "\n\n".join(reversed(parts) if question_last else parts)


def _ask(env: AnswerEnvelope, question: str, options: list[str]) -> None:
    """Reply with a clarification question. With two or more options the user can click one; otherwise they type."""
    env.status, env.debug.mode = "clarification", "clarify"
    env.options = options[:4] if len(options) >= 2 else []
    env.answer = "\n".join([question, *(f"- {o}" for o in env.options)])


class Orchestrator:
    def __init__(
        self,
        *,
        deps: DataDeps,
        sql_llm: ModelHandle,
        response_llm: ModelHandle,
        sinks: list[TraceSink] | None = None,
        guard_llm: ModelHandle | None = None,
    ):
        self.deps = deps
        self.kb: Knowledge = deps.kb
        self.settings: Settings = deps.settings
        self.answer_cache = AnswerCache(self.settings.answer_cache_seconds, reask_s=self.settings.answer_cache_reask_minutes * 60)
        self.sql_llm = sql_llm
        wait = self.settings.answer_timeout_seconds
        if wait > 0 and not is_claude(response_llm.model):  # a silent gpt-oss must not hold the answer back: Claude writes instead
            response_llm = replace(response_llm, backup=sql_llm, attempt_timeout=wait)
        self.response_llm = response_llm  # summaries and titles
        self.answer_llm = sql_llm if self.settings.answer_model == "claude" else response_llm  # what the user reads
        self.sinks = list(sinks or [])
        self.tools = build_data_tools(deps)
        self.catalog_agent = build_catalog_agent(sql_llm, self.tools, self.kb, max_steps=self.settings.catalog_max_steps)
        self.sql_agent = build_sql_agent(sql_llm, self.tools, self.kb)
        self.knowledge_agent = build_knowledge_agent(self.answer_llm, self.tools)
        self.analyst_agent = build_analyst_agent(sql_llm, self.sql_agent.as_tool(), self.tools, kb=self.kb,
                                                 max_tasks=self.settings.analyst_max_sql_tasks,
                                                 parallel=self.settings.analyst_parallel_tasks_enabled)
        self.action_agent = build_action_agent(sql_llm, make_action_tools(self.settings.resolve_path(self.settings.output_dir)))
        self.supervisor = build_supervisor(sql_llm, [
            catalog_tool(self.catalog_agent, self.kb, in_code=self.settings.catalog_plan_in_code_enabled,
                         handoff=self.settings.catalog_plan_handoff_enabled),
            self.sql_agent.as_tool(), self.analyst_agent.as_tool(),
            knowledge_tool(self.knowledge_agent), self.action_agent.as_tool(),
        ])
        self.deep_agent = build_deep_agent(sql_llm, self.tools, [knowledge_tool(self.knowledge_agent), self.action_agent.as_tool()],
                                           self.kb, max_steps=self.settings.deep_analysis_max_steps)
        s = self.settings
        agents = {a.name for a in (self.supervisor, self.catalog_agent, self.sql_agent, self.knowledge_agent, self.analyst_agent,
                                   self.action_agent, self.deep_agent)}
        if unknown := sorted(set(s.agent_input_budgets) - agents):
            raise ValueError(f"AGENT_INPUT_BUDGETS: no agent is called {', '.join(unknown)}. Agents: {', '.join(sorted(agents))}")
        self.versions = versions(s) if s.record_versions_enabled else {}
        self.writer = AnswerWriter(self.answer_llm, refs=s.number_placeholders_enabled, cited_only=s.cited_numbers_enforce_enabled)
        if s.typed_gaps_enabled or s.gap_check_enabled:
            for agent in (self.sql_agent, self.analyst_agent, self.supervisor, self.deep_agent):
                ask_for_gaps(agent)
        self.policy = policy_text(s) if s.shared_policy_enabled else ""
        if self.policy:
            for agent in (self.supervisor, self.catalog_agent, self.sql_agent, self.analyst_agent, self.deep_agent):
                agent.system_prompt = f"{agent.system_prompt}\n\n{self.policy}"
        self.patterns = verified_patterns(self.kb, s.sql_row_limit) if s.trust_label_enabled else set()
        self.freshness = Freshness(deps.mcp, self.kb, s.data_as_of_cache_seconds) if s.data_as_of_enabled else None
        # company guardrails: rules added to the prompts, an input check and an output check
        self.guardrails = deps.guardrails
        self.guard_llm = guard_llm or sql_llm
        if self.guardrails is not None:
            self.scrubber = Scrubber(self.kb.tables, {c.name for p in self.kb.tables.values() for c in p.columns})
            self.guard_system = load_prompt("input_guard")
            for agent in (self.supervisor, self.deep_agent, self.knowledge_agent, self.action_agent, self.writer.agent):
                rules = self.guardrails.prompt_for(agent.name)
                if rules:
                    agent.system_prompt = f"{agent.system_prompt}\n\n---\n\n{rules}"

    async def answer(
        self,
        message: str,
        user: UserAccess,
        conversation_context: ConversationContext | None = None,
        *,
        conversation_id: str | None = None,
        message_id: str | None = None,
        extra_sinks: list[TraceSink] | None = None,
    ) -> AnswerEnvelope:
        t0 = time.monotonic()
        conv_id = conversation_id or (conversation_context.conversation_id if conversation_context else None) or str(uuid.uuid4())
        msg_id = message_id or str(uuid.uuid4())
        tracer = Tracer([*self.sinks, *(extra_sinks or [])], message_id=msg_id)
        env = AnswerEnvelope(conversation_id=conv_id, message_id=msg_id)
        env.debug.run_id = tracer.run_id
        # the limit of model calls is for finding the answer (see _answer): writing it is always possible
        ctx = RunContext(tracer=tracer, budget=Budget.from_settings(self.settings).model_copy(update={"max_llm_calls": 0}), user=user,
                         extras=self.settings.engine_options())
        ctx.extras[QUESTION_KEY] = message
        ctx.extras[CONVERSATION_KEY] = conv_id
        if self.versions:
            await tracer.emit("tool_call", agent="orchestrator", name="versions", payload={"output": self.versions})
        try:
            with traced_question(tracer):  # every Databricks call of this question is recorded
                await self._answer(message, user, conversation_context, ctx, env)
        except Exception as exc:  # never an exception to the user
            env.status, env.answer = "failed", "Sorry, something went wrong while answering. Please try again."
            env.debug.mode, env.debug.error = "failed", f"{type(exc).__name__}: {str(exc)[:300]}"
            await tracer.emit("error", agent="orchestrator", status="error", payload={"error": env.debug.error})
        _personal_data_outcome(env, ctx)
        tidy_envelope(env)  # leaked tool markup out, answers as bullet points (in code, whatever the model wrote)
        if self.guardrails is not None:
            await check_output(env, self.guardrails, self.scrubber, ctx)
        self._declined_part_note(env, ctx)  # after the output check, which refuses answers holding the refusal text
        standardise_envelope(env)  # one format for amounts and for long periods of time, whatever the model wrote
        await self._label(env, ctx)
        self._remember(env, ctx)
        results = list(ctx.extras.get(RESULTS_KEY, {}).values())
        env.debug.sql = [r.sql for r in results]
        env.debug.sql_not_run = [f"-- NOT RUN: {why[:300]}\n{sql}" for sql, why in ctx.extras.get(FAILED_KEY, [])]
        env.debug.tables_used = sorted({t for r in results for t in r.tables})
        env.debug.llm_calls = ctx.counters.llm_calls
        env.debug.input_tokens = ctx.counters.input_tokens
        env.debug.output_tokens = ctx.counters.output_tokens
        env.debug.cache_read_tokens = ctx.counters.cache_read_tokens
        env.debug.cache_write_tokens = ctx.counters.cache_write_tokens
        env.debug.reasoning_tokens = ctx.counters.reasoning_tokens
        env.debug.models_used = list(ctx.counters.models)
        env.debug.used_knowledge = bool(ctx.extras.get(KNOWLEDGE_KEY)) or env.debug.mode == "general"
        last = list(results)[-1:] if results else []
        if last:
            env.debug.result_row_count = last[0].row_count
            env.debug.result_preview = [[v if isinstance(v, (str, int, float, bool)) or v is None else str(v) for v in row]
                                        for row in last[0].rows[:5]]
        env.debug.domains = sorted({p.meta.domain for t in env.debug.tables_used
                                    if (p := self.kb.resolve_table(t)) is not None and p.meta.domain})
        env.debug.sql_calls = ctx.counters.sql_calls
        env.debug.filters = extract_filters(env.debug.sql, self.kb) if env.debug.sql else {}
        env.answer_context = answer_context(env, conversation_context, self.kb.domains)
        saved = ctx.extras.get(FILES_KEY, [])
        env.files = [{"name": f["name"], "path": f["url"]} for f in saved]  # download URL, never a server path
        env.debug.local_files = [f["path"] for f in saved]
        env.debug.latency_ms = round((time.monotonic() - t0) * 1000, 1)
        if env.debug.stop_reason:  # saved with the other steps, so unfinished questions can be found in the logs
            await tracer.emit("tool_call", agent="orchestrator", name="unfinished", started_at=utcnow(), ended_at=utcnow(),
                              payload={"input": env.debug.stop_reason,
                                       "output": f"stopped after {env.debug.latency_ms / 1000:.0f} s, "
                                                 f"{ctx.counters.llm_calls} model calls, {ctx.counters.sql_calls} queries"})
        await tracer.emit("answer", agent="orchestrator", payload={
            "mode": env.debug.mode, "status": env.status, "classification": env.debug.classification,
            "stop_reason": env.debug.stop_reason,
            "latency_ms": env.debug.latency_ms, "llm_calls": env.debug.llm_calls, "sql_calls": env.debug.sql_calls,
        })
        return env

    async def _label(self, env: AnswerEnvelope, ctx: RunContext) -> None:
        """How far the answer can be trusted, and how old its data is. An answer given again keeps its own."""
        results = ctx.extras.get(RESULTS_KEY, {})
        if not results or env.status not in ("answered", "partial") or env.debug.cache_hit:
            return
        cited = [results[i] for i in ctx.extras.get(CITED_KEY, []) if i in results] or list(results.values())
        if self.settings.trust_label_enabled:
            doubts = (env.status == "partial" or bool(env.debug.unsupported_numbers) or bool(env.debug.stop_reason)
                      or bool(disagreements(cited, self.kb)))
            env.trust_label = trust_label(cited, self.patterns, self.kb, self.settings.sql_row_limit, doubts=doubts)
        if self.freshness is not None:
            as_of = await self.freshness.as_of(sorted({t for r in cited for t in r.tables}))
            if as_of is not None:
                env.data_as_of = as_of.isoformat()
                env.notices.append(f"Data as of {as_of.day} {as_of:%b %Y}.")

    def _declined_part_note(self, env: AnswerEnvelope, ctx: RunContext) -> None:
        """A mixed message: say which part was not answered, after the answer to the finance part."""
        part = ctx.extras.get(DECLINED_PART_KEY)
        if not part or env.status in ("declined", "failed"):
            return
        line = f"I did not answer the part about {part}: {out_of_scope_reply(self.guardrails)}"
        if env.answer.lstrip().startswith("- "):  # answers are bullet points
            line = "- " + line
        env.answer = f"{env.answer.rstrip()}\n\n{line}" if env.answer.strip() else line

    def _remember(self, env: AnswerEnvelope, ctx: RunContext) -> None:
        key = ctx.extras.get(ANSWER_CACHE_KEY)
        if (key is None or env.status != "answered" or env.files or env.debug.cache_hit or env.debug.unsupported_numbers
                or env.options or env.debug.mode in ("clarify", "declined", "failed")):
            return
        self.answer_cache.given(key, env.conversation_id)
        self.answer_cache.put(key, {
            "answer": env.answer, "how_calculated": env.how_calculated, "suggestions": list(env.suggestions),
            "trust_label": env.trust_label, "data_as_of": env.data_as_of,
            "tables": env.tables, "notices": list(env.notices), "mode": env.debug.mode,
            "classification": env.debug.classification, "standalone_question": env.debug.standalone_question,
            "knowledge": bool(ctx.extras.get(KNOWLEDGE_KEY)), "results": dict(ctx.extras.get(RESULTS_KEY, {})),
        })

    async def _answer(self, message: str, user: UserAccess, conversation: ConversationContext | None,
                      ctx: RunContext, env: AnswerEnvelope) -> None:
        if not user.has_access:
            await log_decision(ctx, "access_check", "block", "role_access", "no role is assigned to this user")
            env.status, env.debug.mode = "declined", "declined"
            env.answer = f"You do not have access to {get_pack().assistant_name} data yet. Please ask an administrator to assign you a role."
            return
        await log_decision(ctx, "access_check", "allow", "role_access", f"role {user.role.name}")
        if which := greeting.kind(message):  # "Hi", "thanks", "bye": a fixed reply, nothing is read and nothing is refused
            env.status, env.debug.mode = "answered", "general"
            env.answer = greeting.reply(which)
            return
        # the analysis stops early enough to leave time for writing the answer from what was found
        total = ctx.budget.max_seconds
        work = ctx.child(total - min(self.settings.answer_reserve_seconds, total * 0.25))
        work.budget = Budget.from_settings(self.settings)
        task = supervisor_input(message, conversation, question_last=self.settings.question_last_enabled)
        sup = self.supervisor
        specs = [t.spec for t in sup.tools] + ([sup.finish_tool] if sup.finish_tool else [])
        routing = asyncio.create_task(traced_complete(
            self.sql_llm, work, agent="supervisor", step=1, system=sup.system_prompt, messages=[Message.user(task)],
            tools=specs, max_tokens=sup.max_tokens))
        try:
            if self.guardrails is not None:
                # runs alongside the routing call; nothing else (no tool, no data) happens before its verdict
                try:
                    verdict = await check_input(message, self.guardrails, self.guard_llm, work, self.guard_system)
                except BaseException:
                    await _discard(routing)
                    raise
                if verdict.blocked:
                    await _discard(routing)
                    _refuse(env, verdict)
                    return
            first = await routing
        except (LLMError, TimeoutError, asyncio.TimeoutError) as exc:
            env.status, env.debug.mode, env.debug.error = "failed", "failed", f"supervisor: {exc}"
            env.answer = "The assistant is not available right now. Please try again in a moment."
            if isinstance(exc, RequestTooLarge):
                env.debug.stop_reason = "too_large"
                env.answer = "Your message is too long for me to process. Please shorten it and ask again."
            return
        route = parse_route(first, message)
        if not (conversation and conversation.has_history):
            route.standalone_question = message  # nothing to refer back to: a rewrite could only add words
        if route.finance_part and route.declined_part and not route.refusal:
            # a finance question mixed with something outside finance: answer the finance part only, decline the rest
            route.standalone_question = route.finance_part
            ctx.extras[DECLINED_PART_KEY] = route.declined_part
            await log_decision(ctx, "scope_check", "change", "out_of_scope_part", f"not answered: {route.declined_part}")
        elif self.settings.topic_followups_enabled and not route.refusal:
            await self._follow_up(message, user, conversation, route, ctx)
        env.debug.classification, env.debug.standalone_question = route.classification, route.standalone_question
        await ctx.tracer.emit("route", agent="supervisor", step=1, payload=route.model_dump())
        question = ctx.extras[ASKED_KEY] = route.standalone_question
        if self.settings.sql_routed_tables:
            near = self.kb.candidate_tables(question, user.domains)
            ctx.extras[AREAS_KEY] = {d for d in (*(self.kb.tables[t].meta.domain for t in near),
                                                 *self.kb.areas_of(question, user.domains, near)) if d}
        if self.settings.cited_numbers_enforce_enabled:
            add_number_check(work, [question, message], agent=self.supervisor.name, cited_only=True)

        if self.guardrails is not None:  # the scope check that sees the conversation
            message_text = refusal_message(self.guardrails, route.refusal) if route.refusal else ""
            await log_decision(ctx, "scope_check", "block" if message_text else "allow",
                               route.refusal if message_text else "in_scope",
                               route.reason or f"routed as {route.classification}")
            if message_text:
                _refuse(env, Verdict(verdict=route.refusal, message=message_text))
                return

        if route.clarify_question or len(route.options) >= 2:  # not clear: ask before reading any data
            _ask(env, route.clarify_question or CLARIFY_TEXT, route.options)
            return

        if (self.settings.clarify_missing_company and get_pack().entity.ask and route.company == "missing"
                and route.classification != "general"):
            started = utcnow()
            ask = await company_clarification(self.deps, user, message, question)
            if ask is not None:
                env.status, env.debug.mode = "clarification", "clarify"
                env.answer, env.options = ask
                await ctx.tracer.emit("tool_call", agent="clarify", name="ask_company", started_at=started,
                                      ended_at=utcnow(), payload={"input": question, "output": env.options})
                return

        cache_key = None
        if route.classification != "workflow" and not route.clarify_question:
            role = user.role
            scope = (role.name, tuple(sorted(role.domains)), role.pii_allowed) if role else ()
            cache_key = self.answer_cache.key(question, scope, conversation.user_hint if conversation else None)
        if cache_key is not None:
            ctx.extras[ANSWER_CACHE_KEY] = cache_key
            if (hit := self.answer_cache.get(cache_key)) is not None:
                if not self.answer_cache.asked_again(cache_key, env.conversation_id):
                    _restore(env, ctx, hit)
                    self.answer_cache.given(cache_key, env.conversation_id)
                    await log_decision(ctx, "answer_cache", "allow", "same_question", "the same question was answered before: same answer")
                    return
                await log_decision(ctx, "answer_cache", "change", "asked_again", "asked again a moment later: worked out again")

        if route.classification == "general":
            env.debug.mode = "general"
            result = await self.knowledge_agent.run(question, work)
            if OUT_OF_SCOPE_MARKER in (result.answer or ""):  # the knowledge agent says it is outside the allowed scope
                await log_decision(ctx, "scope_check", "block", "out_of_scope", "general question outside the allowed scope (marker)")
                _refuse(env, Verdict(verdict="out_of_scope", message=out_of_scope_reply(self.guardrails)))
                return
            env.status = "partial" if result.status == "partial" else "answered"
            env.answer = result.answer
            if result.status == "partial":
                env.debug.stop_reason = result.stop_reason
                if result.fallback:
                    env.answer = f"{UNFINISHED_TEXT.get(result.stop_reason, UNFINISHED_TEXT['empty'])} Please try again."
            return

        draft: SupervisorDraft
        if route.classification == "simple_data":
            hints = [conversation.user_hint] if conversation and conversation.user_hint else []
            success, attempt = await run_fast_path(question, deps=self.deps, llm=self.sql_llm, ctx=work, extra_hints=hints,
                                                   policy=self.policy)
            env.debug.fast_path = attempt
            if attempt.ask:  # the tables show the request can be read in more than one way
                _ask(env, attempt.ask, attempt.options)
                return
            if success is not None:
                env.debug.mode = "fast"
                draft = SupervisorDraft(status="answered", how_calculated=success.explanation,
                                        result_ids=[success.result.result_id])
            else:
                env.debug.mode = "fast->react"
                result = await (self._deep(question, message, conversation, work, attempt.as_context())
                                if self.settings.deep_analysis else sup.run(question, work, context="\n\n".join(
                                    c for c in (attempt.as_context(), conversation.as_text() if conversation else "") if c)))
                draft = draft_from(result, ctx)
        elif self.settings.deep_analysis and route.classification == "complex":
            env.debug.mode = "deep"
            draft = draft_from(await self._deep(question, message, conversation, work), ctx)
        else:  # complex and workflow
            env.debug.mode = "react"
            # continue from the classification call: its route call (and any first agent call) runs as step 1
            result = await sup.run(task, work, initial=first)
            draft = draft_from(result, ctx)

        await self._finish(question, draft, ctx, env)

    async def _follow_up(self, message: str, user: UserAccess, conversation: ConversationContext | None, route: Route,
                         ctx: RunContext) -> None:
        """A follow-up that only changes the period or the company: the full question comes from code. A longer analysis by the
        supervisor goes on from its own first step, so it keeps its own wording."""
        last = conversation.turns[-1] if conversation and conversation.turns else None
        if last is None or not last.topic or route.classification == "workflow" or (
                route.classification == "complex" and not self.settings.deep_analysis):
            return
        full = await change_one_detail(self.deps, user, message, last.question, last.entities)
        if full is None:
            return
        route.standalone_question, route.clarify_question, route.options, route.company = full, "", [], "not_needed"
        if route.classification == "general":  # the question it continues was about data
            route.classification = "simple_data"
        await ctx.tracer.emit("tool_call", agent="orchestrator", name="followup_in_code", payload={"input": message, "output": full})

    async def _deep(self, question: str, message: str, conversation: ConversationContext | None, work: RunContext,
                    *more: str) -> AgentResult:
        """The question, with the conversation as background, to the agent that has the data tools itself."""
        parts = [*more]
        if conversation:
            parts += [conversation.as_text(), conversation.user_hint or ""]
        context = "\n\n".join(p for p in parts if p)
        # figures of earlier turns must be queried again, so they do not count
        add_number_check(work, [question, message], cited_only=self.settings.cited_numbers_enforce_enabled)
        return await self.deep_agent.run(question, work, context=context or None)

    def _check_draft(self, draft: SupervisorDraft, ctx: RunContext) -> None:
        """Before the answer is written: say what is missing, and which results contradict each other."""
        ctx.extras[CITED_KEY] = list(draft.result_ids)
        found: list[str] = []
        if self.settings.gap_check_enabled and draft.gaps and draft.status in ("answered", "partial"):
            draft.status = "partial"
            found += gap_caveats(draft.gaps)
        if self.settings.disagreement_flags_enabled:
            store = ctx.extras.get(RESULTS_KEY, {})
            found += disagreements([store[i] for i in draft.result_ids if i in store], self.kb)
        draft.caveats = [*found, *draft.caveats]

    async def _finish(self, question: str, draft: SupervisorDraft, ctx: RunContext, env: AnswerEnvelope) -> None:
        self._check_draft(draft, ctx)
        env.status = draft.status
        env.debug.stop_reason = draft.unfinished
        if not draft.write:  # stopped before anything was found: a fixed reply, with the status of any planned steps
            env.answer = "\n\n".join(t for t in (draft.answer, format_steps(draft, ctx.extras.get(PLAN_KEY))) if t)
            return
        if draft.status == "clarification":
            env.options = [a for a in draft.alternatives if a][:5]
        if draft.status == "declined":
            env.answer = draft.answer or "This request is outside what you can access or what the assistant may do."
            await log_decision(ctx, "answer_check", "block", "assistant_declined", env.answer)
            return
        written = await self.writer.write(question, draft, ctx)
        if written.unsupported:
            reason = "numbers not found in the data, shown with a caveat: " + ", ".join(written.unsupported)
        else:
            reason = "rewritten to remove numbers not in the data" if written.rewrites else "all numbers found in the data"
        await log_decision(ctx, "number_check", "change" if written.rewrites or written.unsupported else "allow",
                           "numbers_from_data", reason)
        env.answer = written.answer or draft.answer
        steps_text = format_steps(draft, ctx.extras.get(PLAN_KEY))
        if steps_text:
            env.answer = f"{env.answer}\n\n{steps_text}"
            if any(s.status == "not_done" for s in draft.steps) and env.status == "answered":
                env.status = "partial"
        env.how_calculated = written.how_calculated
        env.suggestions = written.suggestions
        env.tables = tables_for(ctx, draft)
        env.notices += [c for c in draft.caveats if c][:3]
        if written.unsupported:
            env.debug.unsupported_numbers = written.unsupported
            env.notices.append("Some figures in this answer could not be checked against the data: "
                               + ", ".join(written.unsupported) + ". Please verify them before use.")
        if not env.answer:
            env.status = "failed"
            env.answer = "I could not produce an answer to this question."
