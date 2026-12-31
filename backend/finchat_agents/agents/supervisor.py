"""Supervisor agent: classifies in its first call (route tool), delegates to agents, submits a structured result."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from text2sql_kit.llm.types import LLMResult, ModelHandle, ToolSpec
from ..pack import get_pack
from text2sql_kit.runtime.agent import Agent
from text2sql_kit.runtime.tools import Tool, ToolContext
from .specialists import load_prompt

Classification = Literal["general", "simple_data", "complex", "workflow"]
_WORDS = get_pack().wording
_ENTITY = get_pack().entity
ROUTE_TOOL = "route"

ROUTE_SPEC = ToolSpec(
    name=ROUTE_TOOL,
    description="Classify the request. Call this in your first response: general (no company data), simple_data "
                "(one simple data question), complex (comparisons, several questions, mixed, files, unclear) or workflow "
                "(the user lists steps to carry out).",
    input_schema={
        "type": "object",
        "properties": {
            "classification": {"type": "string", "enum": ["general", "simple_data", "complex", "workflow"]},
            "standalone_question": {"type": "string", "description": "Only when the request cannot be understood without earlier turns ('that', 'same period'): the request rewritten to stand alone, adding only what it points back to. Leave empty for a request that makes sense on its own."},
            "company": {"type": "string", "enum": ["named", "all_or_by_company", "missing", "not_needed"],
                        "description": "For every data request. named: it, or the earlier question it follows up, says "
                                       f"which {_ENTITY.one}. all_or_by_company: it asks for all {_ENTITY.many}, a split or "
                                       f"comparison by {_ENTITY.one}, or which {_ENTITY.one}. missing: it does not say which {_ENTITY.one}. "
                                       "not_needed: no company data is asked for."},
            "finance_part": {"type": "string",
                             "description": f"Only when the message mixes a {_WORDS.area_list} or data request with a part outside "
                                            f"them (a recipe, a sports result, ...): the message with only the {_WORDS.area_or} "
                                            "part, written to stand alone. Otherwise leave it out."},
            "declined_part": {"type": "string",
                              "description": f"With finance_part: a few words naming the part outside {_WORDS.area} that is not "
                                             "answered, e.g. 'a dinner recipe'."},
            "clarify_question": {"type": "string",
                                 "description": "Only when the request is not clear enough to answer correctly: one short "
                                                "question to the user saying what is needed. The user is asked before "
                                                "any data is read. Otherwise leave it out."},
            "options": {"type": "array", "items": {"type": "string"},
                        "description": "With a clarification, when the readings are known: 2 to 4 complete rewritten "
                                       "requests, one per reading (when the request fits several topics of this "
                                       "conversation, each starts with the topic name, e.g. 'Fixed assets: total "
                                       "additions in Oct 2026'). Leave it out when the user has to type the missing "
                                       "detail."},
            "refusal": {"type": "string", "enum": ["confidentiality", "out_of_scope", "disallowed"],
                        "description": "Only when a company guardrail rule requires a fixed reply to this request. "
                                       "Otherwise leave it out."},
            "reason": {"type": "string"},
        },
        "required": ["classification"],
    },
)

SUPERVISOR_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "partial", "clarification", "declined"]},
        "answer": {"type": "string", "description": "The facts, numbers exactly as the agents returned them."},
        "how_calculated": {"type": "string", "description": "Business-language explanation; empty for general knowledge."},
        "result_ids": {"type": "array", "items": {"type": "string"}},
        "caveats": {"type": "array", "items": {"type": "string"}},
        "alternatives": {"type": "array", "items": {"type": "string"}},
        "steps": {
            "type": "array",
            "description": "Workflows only: every planned step with its outcome.",
            "items": {"type": "object", "properties": {
                "step": {"type": "string"},
                "status": {"type": "string", "enum": ["done", "done_with_caveat", "not_done"]},
                "detail": {"type": "string"}}, "required": ["step", "status"]},
        },
    },
    "required": ["status", "answer"],
}


class Route(BaseModel):
    classification: Classification = "complex"
    standalone_question: str = ""
    reason: str = ""
    options: list[str] = Field(default_factory=list)  # readings to choose from when the request is not clear
    clarify_question: str = ""  # what to ask with those options
    company: str = ""  # the pack's entity (company, hospital, ...): named | all_or_by_company | missing | not_needed
    refusal: str = ""  # guardrail refusal kind: the request gets the fixed reply
    finance_part: str = ""  # a mixed message: only its finance part, which is answered
    declined_part: str = ""  # a mixed message: the part outside finance, named in a few words, which is not answered
    found: bool = False  # False when the model did not call route (then we treat the request as complex)


def parse_route(result: LLMResult, question: str) -> Route:
    call = next((c for c in result.tool_calls if c.name == ROUTE_TOOL), None)
    if call is None:
        return Route(standalone_question=question)
    cls = call.input.get("classification")
    return Route(
        classification=cls if cls in ("general", "simple_data", "complex", "workflow") else "complex",
        standalone_question=str(call.input.get("standalone_question") or question).strip() or question,
        reason=str(call.input.get("reason") or ""),
        options=[str(o).strip() for o in (call.input.get("options") or []) if str(o).strip()][:4]
        if isinstance(call.input.get("options"), list) else [],
        refusal=str(call.input.get("refusal") or "").strip(),
        clarify_question=str(call.input.get("clarify_question") or "").strip(),
        company=str(call.input.get("company") or "").strip(),
        finance_part=str(call.input.get("finance_part") or "").strip(),
        declined_part=str(call.input.get("declined_part") or "").strip()[:120],
        found=True,
    )


GAP_KINDS = ("no_rows", "value_not_found", "no_access", "not_available", "failed")


class Gap(BaseModel):
    """A part of the request that could not be answered from the data (TYPED_GAPS_ENABLED)."""

    kind: Literal["no_rows", "value_not_found", "no_access", "not_available", "failed"] = "failed"
    what: str


class WorkflowStep(BaseModel):
    step: str
    status: Literal["done", "done_with_caveat", "not_done"] = "not_done"
    detail: str = ""


class SupervisorDraft(BaseModel):
    """What the supervisor (or the fast path) hands to the answer writer."""

    status: Literal["answered", "partial", "clarification", "declined", "failed"] = "answered"
    answer: str = ""
    how_calculated: str = ""
    result_ids: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    steps: list[WorkflowStep] = Field(default_factory=list)
    gaps: list[Gap] = Field(default_factory=list)
    unfinished: str = ""  # why the analysis was stopped (a loop stop reason); set in code, never by the model
    write: bool = True  # False: `answer` is a fixed text and there is nothing to word

    @classmethod
    def from_data(cls, data: dict[str, Any] | None, fallback_text: str, partial: bool) -> "SupervisorDraft":
        if not data:
            return cls(status="partial" if partial else "answered", answer=fallback_text)
        clean = {k: v for k, v in data.items() if k in cls.model_fields and k not in ("unfinished", "write") and v is not None}
        if clean.get("status") not in ("answered", "partial", "clarification", "declined"):
            clean["status"] = "partial" if partial else "answered"
        for key in ("result_ids", "caveats", "alternatives"):
            if isinstance(clean.get(key), str):
                clean[key] = [clean[key]]
        steps = []
        for s in clean.pop("steps", None) or []:
            if isinstance(s, dict) and s.get("step"):
                status = s.get("status") if s.get("status") in ("done", "done_with_caveat", "not_done") else "not_done"
                steps.append(WorkflowStep(step=str(s["step"]), status=status, detail=str(s.get("detail") or "")))
        clean["steps"] = steps
        gaps = clean.pop("gaps", None)
        clean["gaps"] = [Gap(kind=g["kind"] if g.get("kind") in GAP_KINDS else "failed", what=str(g["what"]).strip()[:200])
                         for g in (gaps if isinstance(gaps, list) else []) if isinstance(g, dict) and str(g.get("what") or "").strip()]
        draft = cls(**clean)
        if partial and draft.status == "answered":
            draft.status = "partial"
        return draft


def route_tool() -> Tool:
    async def handler(args: dict[str, Any], tctx: ToolContext) -> str:
        return f"Classification recorded: {args.get('classification')}. Continue with the agents."

    return Tool(spec=ROUTE_SPEC, handler=handler)


PLAN_KEY = "plan"  # RunContext.extras: the recorded workflow plan


def record_plan_tool() -> Tool:
    spec = ToolSpec(
        name="record_plan",
        description="Workflows: record the numbered plan before carrying it out (shown to the user with per-step status).",
        input_schema={"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "string"}}},
                      "required": ["steps"]},
    )

    async def handler(args: dict[str, Any], tctx: ToolContext) -> str:
        steps = [str(s).strip() for s in (args.get("steps") or []) if str(s).strip()]
        if not steps:
            from text2sql_kit.runtime.tools import ToolError

            raise ToolError("Give the plan as a list of steps.")
        tctx.run.extras[PLAN_KEY] = steps
        await tctx.run.tracer.emit("plan", agent=tctx.agent, step=tctx.step, payload={"steps": steps})
        return f"Plan recorded ({len(steps)} steps). Carry them out in order and report each step's status at the end."

    return Tool(spec=spec, handler=handler, parallel_safe=False)


def build_supervisor(llm: ModelHandle, agent_tools: list[Tool], **kw: Any) -> Agent:
    return Agent(
        "supervisor",
        load_prompt("supervisor"),
        llm,
        [route_tool(), record_plan_tool(), *agent_tools],
        output_schema=SUPERVISOR_SCHEMA,
        **kw,
    )
