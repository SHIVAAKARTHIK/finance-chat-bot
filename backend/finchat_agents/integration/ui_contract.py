"""v3 AnswerEnvelope -> the response object the existing UI renders (its field names and types).

UI contract (from the backend's integration report):
- status: success | clarification | declined | error
- breakdown and follow_up_questions are JSON-encoded *strings*
- table: {columns: [{key, label, numeric}], rows, total_rows, truncated} or null
- source: {tables, row_count, truncated, description, period}; explanation: {kpi, calculation_steps, filters, period,
  caveats, approval, row_count, truncated}; timing: {total_ms, total_seconds, ...}

Rules kept from v3: never any SQL in the payload (`source.sql` is omitted), never KPI data (`explanation.kpi` is null),
every number comes from the envelope (built from tool results), nothing is invented here.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..agents.orchestrator import AnswerEnvelope
from ..agents.tidy import strip_markup, unescape_markup

STATUS_TO_UI = {"answered": "success", "partial": "success", "clarification": "clarification",
                "declined": "declined", "failed": "error"}
DELTA_CHARS = 64


def chunk_text(text: str, size: int = DELTA_CHARS) -> list[str]:
    """Split the answer into delta pieces of at most `size` characters, on word boundaries where possible.
    Joining the pieces gives back exactly `text`."""
    if not text:
        return []
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            space = text.rfind(" ", start + 1, end)
            if space > start:
                end = space + 1  # keep the space with the left piece
        out.append(text[start:end])
        start = end
    return out


def _label(key: str) -> str:
    return re.sub(r"[_\s]+", " ", str(key)).strip().capitalize() or str(key)


def _numeric(values: list[Any]) -> bool:
    present = [v for v in values if v is not None and v != ""]
    if not present:
        return False
    for v in present:
        if isinstance(v, bool):
            return False
        if isinstance(v, (int, float)):
            continue
        try:
            float(str(v).replace(",", ""))
        except ValueError:
            return False
    return True


def _cell(v: Any) -> str:
    """The UI types table cells as strings (Record<string, string>[]): None becomes an empty string."""
    return "" if v is None else str(v)


def _notes_markdown(notices: list[str]) -> str:
    """The UI hides `explanation` when it has no KPI, so notices (caveats) are also added to the answer text."""
    return "\n\n" + "\n".join(f"Note: {n}" for n in notices) if notices else ""


def ui_table(table: dict[str, Any] | None, total_rows: int | None) -> dict[str, Any] | None:
    if not table:
        return None
    cols = [str(c) for c in table.get("columns") or []]
    rows = table.get("rows") or []
    keys = list(dict.fromkeys(cols))
    columns = [{"key": k, "label": _label(k), "numeric": _numeric([r[i] if i < len(r) else None for r in rows])}
               for i, k in enumerate(keys)]
    records = [{k: _cell(r[i] if i < len(r) else None) for i, k in enumerate(keys)} for r in rows]
    total = max(total_rows or 0, len(records))
    return {"columns": columns, "rows": records, "total_rows": total, "truncated": total > len(records)}


def _files_markdown(files: list[dict[str, str]]) -> str:
    if not files:
        return ""
    return "\n\nFiles: " + ", ".join(f"[{f.get('name')}]({f.get('path')})" for f in files)


def _short(table: str) -> str:
    return table.split(".")[-1]


def source_names(domains: list[str], labels: dict[str, str] | None) -> str | None:
    """The source shown to users: the business names of the domains an answer read, or None when it read no data.
    Used for a new reply and for history, so both show the same text."""
    return ", ".join((labels or {}).get(x, x) for x in dict.fromkeys(domains) if x) or None


def usage_body(*, input_tokens: int | None, output_tokens: int | None, cached_input_tokens: int | None = 0,
               reasoning_tokens: int | None = 0, llm_calls: int | None = None) -> dict[str, Any] | None:
    """Tokens used for one question, in parts that add up to the total: input (cached prompt included), output (the
    answer and tool calls) and reasoning. Providers count reasoning inside their output tokens, so it is split out here.
    `reasoning_tokens` is None when it was not recorded (older rows)."""
    if input_tokens is None and output_tokens is None:
        return None
    generated = int(output_tokens or 0)
    reasoning = min(int(reasoning_tokens), generated) if reasoning_tokens is not None else None
    prompt = int(input_tokens or 0) + int(cached_input_tokens or 0)
    return {"input_tokens": prompt, "cached_input_tokens": int(cached_input_tokens or 0),
            "output_tokens": generated - (reasoning or 0), "reasoning_tokens": reasoning,
            "total_tokens": prompt + generated, "llm_calls": llm_calls}


def to_ui_body(env: AnswerEnvelope, *, query: str, user_id: str, session_id: str | None,
               total_ms: float | None = None, domain_labels: dict[str, str] | None = None,
               show_source: bool = True, show_how_calculated: bool = True) -> dict[str, Any]:
    d = env.debug
    status = STATUS_TO_UI.get(env.status, "error")
    answer = strip_markup(unescape_markup(env.answer or "")).strip() + _notes_markdown(env.notices) + _files_markdown(env.files)
    tables_used = list(dict.fromkeys(d.tables_used))
    # Users see business names only: the domain (for example "Accounts receivable"), never table or column names.
    domains = d.domains if tables_used else []
    labels = [(domain_labels or {}).get(x, x) for x in dict.fromkeys(domains)]
    source_text = source_names(domains, domain_labels) if show_source else None
    how = strip_markup(unescape_markup(env.how_calculated or "")).strip()
    if not how and tables_used and env.status in ("answered", "partial"):
        # the model sometimes leaves it out: a data answer always says where it comes from
        how = f"Based on {source_names(domains, domain_labels) or 'company'} data."
    if not show_how_calculated:
        how = ""
    row_count = d.result_row_count
    table = ui_table(env.tables[0] if env.tables else None, row_count if len(env.tables) == 1 else None)
    truncated = bool(table and table["truncated"])
    steps = [s.strip(" -•\t") for s in how.splitlines() if s.strip(" -•\t")]
    verified = env.status == "answered" and not d.unsupported_numbers
    seconds = round(total_ms / 1000, 3) if total_ms is not None else None
    return {
        "status": status,
        "message": answer,
        "conversation_id": env.conversation_id,
        "user_id": user_id,
        "session_id": session_id,
        "user_question": query,
        "resolved_question": d.standalone_question or query,
        "role": "assistant",
        "answer": answer,
        "breakdown_title": None,
        "breakdown": json.dumps([]),
        "table": table,
        "source_message": how or None,
        "source_label": source_text,
        "source_used": source_text,
        # for a clarification the follow-ups are the choices (each is a complete question the UI can send as is)
        "follow_up_questions": json.dumps(list(env.options if env.status == "clarification" and env.options
                                               else env.suggestions), ensure_ascii=False),
        "clarification_options": list(env.options),
        # "Answering for" line: business names only; other_topics are the topics the user can switch to
        "answer_context": env.answer_context.model_dump() if env.answer_context else None,
        "clarification_question": answer if env.status == "clarification" else None,
        "trace_id": env.message_id,
        "source": ({"tables": labels, "row_count": row_count, "truncated": truncated,
                    "description": None, "period": None} if tables_used and show_source else None),
        "trust_label": env.trust_label or None,
        "data_as_of": env.data_as_of or None,
        "verification": "verified" if verified else "unverified",
        "explanation": {
            "kpi": None,  # v3 has no KPIs
            "calculation_steps": steps,
            "filters": [],  # column names are technical; the "how calculated" text carries the business description
            "period": None,
            "caveats": list(env.notices),
            "approval": None,
            "row_count": row_count,
            "truncated": truncated,
        },
        "timing": {"total_ms": int(total_ms) if total_ms is not None else None, "total_seconds": seconds,
                   "llm_ms": None, "databricks_ms": None, "memory_ms": None, "code_ms": None, "steps": []},
        "usage": usage_body(input_tokens=d.input_tokens, output_tokens=d.output_tokens,
                            cached_input_tokens=d.cache_read_tokens + d.cache_write_tokens,
                            reasoning_tokens=d.reasoning_tokens, llm_calls=d.llm_calls),
    }
