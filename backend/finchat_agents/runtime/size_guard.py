"""Keep model requests to a safe size, without touching anything an answer is built from.

An agent loop resends the whole conversation on every step. Above the trim limit, old content that is safe to lose is
removed, oldest first:
- results of lookup tools (table search, table pages, joins, stored values, entity and period lookups): the model can call
  the tool again;
- long error texts of earlier attempts: shortened to their first part.
Never changed: the system prompt, the question and its context, everything the model wrote (including its SQL), query
results, calculations, answers of other agents, and the tool results the model has not seen yet. The full records of
every tool call stay with the run, so the number check and the answer tables do not depend on what was trimmed.
A request still above the hard limit is not sent.

Sizes are estimated from the text length, deliberately on the high side.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from ..llm.types import LLMError, Message, TextBlock, ToolResultBlock, ToolSpec, ToolUseBlock

CHARS_PER_TOKEN = 3
TRIM_TO = 0.8  # trim a bit below the limit, so it does not happen again at every step (each trim loses the prompt cache)
KEEP_ERROR_CHARS = 300
# tools whose result is a lookup that can be repeated; anything not listed here is kept whole
REPEATABLE_LOOKUPS = frozenset({
    "search_tables", "describe_table", "get_join_path", "get_column_values", "get_glossary", "resolve_period",
    "resolve_entity",
})
_REMOVED = "[Removed to keep the request small: an earlier {tool} result. Call {tool} again if you still need it.]"
_SHORTENED = " ... [rest of this earlier error removed to keep the request small]"


class RequestTooLarge(LLMError):
    """The request is above the hard limit, so it is not sent."""

    def __init__(self, tokens: int, limit: int):
        super().__init__(f"request of about {tokens} tokens is above the limit of {limit}", retryable=False,
                         provider="size_guard")
        self.tokens = tokens
        self.limit = limit


@dataclass(frozen=True)
class Trimmed:
    lookups: int = 0
    errors: int = 0
    tokens_before: int = 0
    tokens_after: int = 0

    def __bool__(self) -> bool:
        return bool(self.lookups or self.errors)

    def describe(self) -> str:
        return (f"removed {self.lookups} earlier lookup result(s), shortened {self.errors} earlier error(s); "
                f"about {self.tokens_before} -> {self.tokens_after} tokens")


def _block_chars(block: object) -> int:
    if isinstance(block, TextBlock):
        return len(block.text)
    if isinstance(block, ToolUseBlock):
        return len(block.name) + len(json.dumps(block.input, default=str))
    if isinstance(block, ToolResultBlock):
        return len(block.content)
    return 0


def estimate_tokens(system: str, messages: list[Message], tools: list[ToolSpec]) -> int:
    chars = len(system or "")
    chars += sum(len(t.name) + len(t.description) + len(json.dumps(t.input_schema)) for t in tools)
    chars += sum(_block_chars(b) for m in messages for b in m.content)
    return chars // CHARS_PER_TOKEN


def trim_messages(system: str, messages: list[Message], tools: list[ToolSpec], limit: int) -> Trimmed:
    """Trim `messages` in place when the request is above `limit` tokens (0 = never). Returns what was done."""
    before = estimate_tokens(system, messages, tools)
    if limit <= 0 or before <= limit:
        return Trimmed(tokens_before=before, tokens_after=before)
    names = {b.id: b.name for m in messages for b in m.content if isinstance(b, ToolUseBlock)}
    with_results = [i for i, m in enumerate(messages) if any(isinstance(b, ToolResultBlock) for b in m.content)]
    newest = with_results[-1] if with_results else -1  # not seen by the model yet
    size = before
    lookups = errors = 0
    for i in with_results:
        if i == newest:
            break
        blocks = list(messages[i].content)
        changed = False
        for j, block in enumerate(blocks):
            if size <= limit * TRIM_TO:
                break
            if not isinstance(block, ToolResultBlock):
                continue
            tool = names.get(block.tool_use_id, "")
            if block.is_error:
                new = block.content[:KEEP_ERROR_CHARS] + _SHORTENED
                if len(new) >= len(block.content):
                    continue
                errors += 1
            elif tool in REPEATABLE_LOOKUPS:
                new = _REMOVED.format(tool=tool)
                if len(new) >= len(block.content):
                    continue
                lookups += 1
            else:
                continue
            size -= (len(block.content) - len(new)) // CHARS_PER_TOKEN
            blocks[j] = block.model_copy(update={"content": new})
            changed = True
        if changed:
            messages[i] = Message(role=messages[i].role, content=blocks)
    return Trimmed(lookups, errors, before, estimate_tokens(system, messages, tools))
