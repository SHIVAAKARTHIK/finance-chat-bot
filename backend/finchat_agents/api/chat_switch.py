"""Switch the chat off at once. CHAT_ENABLED=false needs a restart; CHAT_KILL_SWITCH_FILE does not: the chat is off for as long as
the file exists (its content does not matter), on every instance that sees the folder. Only new questions are stopped: a question
already being answered is finished, and the history stays visible."""
from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger(__name__)

CHAT_OFF_TEXT = "The assistant is switched off for the moment. Please try again later."


class ChatSwitch:
    def __init__(self, enabled: bool = True, file: Path | None = None):
        self.enabled, self.file = enabled, file
        if file is not None and not file.parent.is_dir():
            log.warning("CHAT_KILL_SWITCH_FILE: its folder does not exist, so the chat cannot be switched off with it yet")

    def is_on(self) -> bool:
        return self.enabled and not (self.file is not None and self.file.exists())
