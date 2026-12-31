"""A copy of the running chats in this process (CONVERSATION_MEMORY_ENABLED).

Answers are saved in the background, so a quick follow-up can be asked before the last answer is in the database. The copy fills that
gap, and stands in when the database does not answer. It never replaces it: with several app instances another one may have answered
in between. Every entry belongs to one user and one conversation."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from .summary import ANSWER_CHARS, TurnRecord

NOT_SAVED_YET_S = 120.0  # a turn older than this that the database does not show was removed there, or never saved
MAX_TURNS = 50


@dataclass
class CopiedChat:
    until: float
    turn_count: int = 0
    context_start: int = 0
    summary: str | None = None
    summary_through: int = 0
    turns: list[tuple[float, TurnRecord]] = field(default_factory=list)  # (when it was added, turn)

    def all_turns(self) -> list[TurnRecord]:
        return [t for _, t in self.turns]


class RecentChats:
    def __init__(self, minutes: float, *, clock: Callable[[], float] = time.monotonic, max_items: int = 500):
        self.keep_s, self.clock, self.max_items = minutes * 60, clock, max_items
        self._items: dict[tuple[str, str], CopiedChat] = {}

    def get(self, conversation_id: str, user_id: str) -> CopiedChat | None:
        key = (conversation_id, user_id)
        chat = self._items.get(key)
        if chat is not None and self.clock() >= chat.until:
            del self._items[key]
            return None
        return chat

    def _open(self, conversation_id: str, user_id: str) -> CopiedChat:
        chat = self.get(conversation_id, user_id) or CopiedChat(until=0.0)
        self._items.pop((conversation_id, user_id), None)
        while len(self._items) >= self.max_items:  # the chat that was quiet longest
            self._items.pop(next(iter(self._items)))
        chat.until = self.clock() + self.keep_s
        self._items[conversation_id, user_id] = chat
        return chat

    def add(self, conversation_id: str, user_id: str, *, turn_count: int, turn: TurnRecord | None, context_start: int = 0,
            summary: str | None = None, summary_through: int = 0) -> None:
        """One finished question. `turn` is None when the answer is not used as context (refused or failed)."""
        chat = self._open(conversation_id, user_id)
        chat.turn_count = max(chat.turn_count, turn_count)
        chat.context_start = max(chat.context_start, context_start)
        if summary_through >= chat.summary_through:
            chat.summary, chat.summary_through = summary, summary_through
        if turn is not None:
            chat.turns = [*chat.turns, (self.clock(), turn.model_copy(update={"answer": turn.answer[:ANSWER_CHARS]}))][-MAX_TURNS:]

    def clear(self, conversation_id: str, user_id: str, turn: int) -> None:
        chat = self.get(conversation_id, user_id)
        if chat is not None:
            chat.context_start = max(chat.context_start, turn)

    def not_saved_yet(self, chat: CopiedChat, newest_saved: int) -> list[TurnRecord]:
        """The turns of the last two minutes that the database does not show."""
        since = self.clock() - NOT_SAVED_YET_S
        return [t for added, t in chat.turns if added > since and t.turn_index > newest_saved]
