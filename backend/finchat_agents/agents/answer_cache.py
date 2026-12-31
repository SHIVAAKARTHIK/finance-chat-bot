"""Same question, same answer: a finished answer is kept for a while and given again for the same question, however it is
worded (case, punctuation, filler words and word order do not matter) and whoever with the same access asks it.

Only complete answers from data or general knowledge are kept. Clarifications, refusals, failures, workflows and anything
that saved a file are always worked out again. A follow-up is keyed by its rewritten (standalone) question.
"""
from __future__ import annotations

import copy
import re
import time
from typing import Any, Callable

_STOP = frozenset(
    "a an the of for in on at to is are was were be been me my we our us you your i it its what whats which who how much many "
    "give show tell display list get find provide please can could would will do does did have has had with from about and "
    "or if then also kindly let know want need see just there".split()
)
_SAME = {"company": "entity", "companies": "entity", "entities": "entity", "legal": "", "ledgers": "ledger"}


def question_key(question: str) -> str:
    """The question reduced to its meaning-bearing words, sorted, so rewordings of one question share a key."""
    words = re.findall(r"[a-z0-9]+", (question or "").lower())
    out = set()
    for w in words:
        w = _SAME.get(w, w)
        if not w or w in _STOP:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(w)
    return " ".join(sorted(out))


class AnswerCache:
    def __init__(self, ttl_s: float, *, clock: Callable[[], float] = time.monotonic, max_items: int = 500,
                 reask_s: float = 0.0):
        self.reask_s = reask_s
        self._given: dict[tuple[Any, str], float] = {}  # (question, conversation) -> when it last got its answer
        self.ttl_s = ttl_s
        self.clock = clock
        self.max_items = max_items
        self._items: dict[Any, tuple[float, dict[str, Any]]] = {}

    @property
    def enabled(self) -> bool:
        return self.ttl_s > 0

    def key(self, question: str, scope: tuple, hint: str | None) -> tuple | None:
        words = question_key(question)
        return (words, scope, hint or "") if self.enabled and words else None

    def get(self, key: tuple) -> dict[str, Any] | None:
        hit = self._items.get(key)
        if hit is None:
            return None
        if self.clock() >= hit[0]:
            self._items.pop(key, None)
            return None
        return copy.deepcopy(hit[1])

    def given(self, key: tuple, conversation: str) -> None:
        if self.reask_s <= 0:
            return
        self._given.pop((key, conversation), None)
        if len(self._given) >= self.max_items:
            self._given.pop(next(iter(self._given)))
        self._given[key, conversation] = self.clock()

    def asked_again(self, key: tuple, conversation: str) -> bool:
        """This conversation got the answer to this question only a moment ago."""
        at = self._given.get((key, conversation))
        return at is not None and self.clock() - at < self.reask_s

    def put(self, key: tuple, entry: dict[str, Any]) -> None:
        if len(self._items) >= self.max_items:
            self._items.pop(next(iter(self._items)))
        self._items[key] = (self.clock() + self.ttl_s, copy.deepcopy(entry))
