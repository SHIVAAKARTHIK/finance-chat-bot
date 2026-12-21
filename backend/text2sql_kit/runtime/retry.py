"""Retry with exponential backoff and jitter for retryable LLM errors (throttling, timeouts, 5xx)."""
from __future__ import annotations

import asyncio
import random
import time
from typing import Awaitable, Callable, TypeVar

from ..llm.types import LLMError

T = TypeVar("T")


def retry_delay(
    error: LLMError,
    attempt: int,
    timeouts: int,
    *,
    attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 20.0,
    deadline: float | None = None,
    clock: Callable[[], float] = time.monotonic,
    timeout_attempts: int = 2,
) -> float | None:
    """Seconds to wait before trying again, or None to give up. `attempt` calls have failed, `timeouts` of them by
    timing out: such a call already used its whole time limit, so it is tried at most `timeout_attempts` times."""
    if not error.retryable or attempt >= attempts or timeouts >= timeout_attempts:
        return None
    delay = min(max_delay, base_delay * (2 ** (attempt - 1))) * random.uniform(0.75, 1.25)
    if deadline is not None and clock() + delay >= deadline:
        return None
    return delay


async def call_with_retry(
    fn: Callable[[], Awaitable[T]],
    *,
    attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 20.0,
    deadline: float | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    clock: Callable[[], float] = time.monotonic,
    on_retry: Callable[[int, LLMError, float], None] | None = None,
    timeout_attempts: int = 2,
) -> T:
    """Call `fn`; on a retryable LLMError wait base*2^n (+-25% jitter, capped) and try again.

    Gives up early when the wait would pass `deadline` (a `clock()` value). Non-retryable errors raise at once.
    Timed-out calls are tried at most `timeout_attempts` times (see `retry_delay`).
    """
    timeouts = 0
    for attempt in range(1, attempts + 1):
        try:
            return await fn()
        except LLMError as exc:
            timeouts += exc.timed_out
            delay = retry_delay(exc, attempt, timeouts, attempts=attempts, base_delay=base_delay, max_delay=max_delay,
                                deadline=deadline, clock=clock, timeout_attempts=timeout_attempts)
            if delay is None:
                raise
            if on_retry:
                on_retry(attempt, exc, delay)
            await sleep(delay)
    raise AssertionError("unreachable")  # pragma: no cover
