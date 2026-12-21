"""An Anthropic client on an in-process fake network, for tests of the Anthropic SDK engine and of projects that use it."""
from __future__ import annotations

import json

try:  # anthropic 2.x uses the httpx2 package; older ones use httpx
    import httpx2 as httpx
except ImportError:  # pragma: no cover
    import httpx

from .engines.anthropic_sdk import run_loop_sdk
from .llm.claude_api import ClaudeApiProvider
from .llm.types import Message, ModelHandle


def _msg(content, stop="tool_use", usage=None):
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-test", "content": content,
            "stop_reason": stop, "stop_sequence": None, "usage": usage or {"input_tokens": 10, "output_tokens": 5}}


def _use(name, args, call_id="tu_1"):
    return {"type": "tool_use", "id": call_id, "name": name, "input": args}


def _text(t):
    return {"type": "text", "text": t}


def make_llm(responses, bodies=None, status=200):
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if bodies is not None:
            bodies.append(json.loads(request.content))
        if status != 200:
            return httpx.Response(status, json={"type": "error", "error": {"type": "invalid_request_error", "message": "bad"}})
        return httpx.Response(200, json=queue.pop(0) if len(queue) > 1 else queue[0])

    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key="sk-test-not-real", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
                            max_retries=0)
    return ModelHandle(ClaudeApiProvider("sk-test-not-real", client=client), "claude-test")


async def _run(llm, ctx, tools=(), max_steps=15, **kw):
    return await run_loop_sdk(llm=llm, system="sys", messages=[Message.user("q")], tools=list(tools), ctx=ctx, agent="test",
                              max_steps=max_steps, **kw)
