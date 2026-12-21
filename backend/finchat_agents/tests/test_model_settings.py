"""What is sent to each Claude model: newer models refuse a temperature, and Claude Sonnet 5 is run with thinking off."""
from __future__ import annotations

import pytest

from finchat_agents.llm.claude_bedrock import ClaudeBedrockProvider, model_options
from finchat_agents.llm.types import Message, ModelHandle

from .conftest import add_tool
from .test_providers import ADD, NS, _FakeAnthropicMessages
from finchat_engine_anthropic.tests.test_sdk_engine import _msg, _run, _text, make_llm

SENT = {"extra_body": {"temperature": 0.0}}
OFF = {"thinking": {"type": "disabled"}}


@pytest.mark.parametrize("model, expected", [
    ("us.anthropic.claude-sonnet-4-5-20250929-v1:0", SENT),
    ("claude-sonnet-4-5", SENT),
    ("us.anthropic.claude-sonnet-5", OFF),
    ("claude-sonnet-5", OFF),
    ("us.anthropic.claude-sonnet-5-20260101-v1:0", OFF),
    ("claude-sonnet-5-5", {}),
    ("us.anthropic.claude-opus-4-8", {}),
    ("claude-opus-4-5-20251101", SENT),
])
def test_settings_depend_on_the_model(model, expected):
    assert model_options(model, 0.0, True) == expected


def test_temperature_can_still_be_turned_off_for_any_model():
    assert model_options("claude-sonnet-4-5", 0.0, False) == {}
    assert model_options("claude-sonnet-5", 0.0, False) == OFF


async def test_the_own_loop_sends_no_temperature_and_no_thinking_to_sonnet_5():
    msgs = _FakeAnthropicMessages()
    provider = ClaudeBedrockProvider("us-east-1", client=NS(messages=msgs))
    await provider.complete("sys", [Message.user("hi")], [ADD], "us.anthropic.claude-sonnet-5", 64, 0.0)
    assert "extra_body" not in msgs.kwargs and msgs.kwargs["thinking"] == {"type": "disabled"}


async def test_the_sdk_engine_uses_the_same_settings(make_ctx):
    bodies: list = []
    llm = make_llm([_msg([_text("Done.")], "end_turn")], bodies=bodies)
    result = await _run(ModelHandle(llm.provider, "claude-sonnet-5"), make_ctx(), [add_tool])
    assert result.status == "final"
    assert "temperature" not in bodies[0] and bodies[0]["thinking"] == {"type": "disabled"}
