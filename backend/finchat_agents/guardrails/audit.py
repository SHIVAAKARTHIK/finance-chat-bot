"""The audit trail of guardrail decisions: every check records allow, block, change or error with its rule and reason.

Decisions about a chat message are trace events (agent "guardrails", step name = the check) and are stored in
finance_chat_message_events, with output_payload {"decision", "rule", "reason"}. Decisions about a request that has no
chat message (login, file download, someone else's conversation) go to the application log "finchat_agents.audit".
Removed content itself is never recorded.
"""
from __future__ import annotations

import logging

from text2sql_kit.audit import Decision, log_decision, short_reason  # noqa: F401

request_log = logging.getLogger("finchat_agents.audit")


def log_request(check: str, decision: Decision, rule: str, reason: str, user_id: str | None = None) -> None:
    request_log.log(logging.INFO if decision == "allow" else logging.WARNING,
                    "guardrail decision=%s check=%s rule=%s user=%s reason=%s",
                    decision, check, rule, user_id or "unknown", short_reason(reason))
