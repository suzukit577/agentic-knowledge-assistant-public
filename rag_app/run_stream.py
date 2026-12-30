"""Coordinate events and cancellation between synchronous retrieval and the HTTP stream."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from queue import Queue
from threading import Event
from time import monotonic

from rag_app.run_events import MAX_PUBLIC_CHANNEL_ITEMS

_CLOSED = object()
_CURRENT_CANCELLATION: ContextVar[CancellationToken | None] = ContextVar(
    "run_cancellation",
    default=None,
)
_CURRENT_DEADLINE: ContextVar[float | None] = ContextVar(
    "run_deadline",
    default=None,
)


class RunCancelledError(RuntimeError):
    """Signal cancellation or disconnection at a safe boundary."""


class RunDeadlineExceededError(RuntimeError):
    """Signal that the turn has exhausted its time limit."""


class CancellationToken:
    """Request shutdown at the next boundary without forcibly terminating the thread."""

    def __init__(self) -> None:
        self._cancelled = Event()

    @property
    def cancelled(self) -> bool:
        return self._cancelled.is_set()

    def cancel(self) -> None:
        self._cancelled.set()

    def raise_if_cancelled(self) -> None:
        if self.cancelled:
            raise RunCancelledError("run was cancelled")


@contextmanager
def cancellation_scope(
    token: CancellationToken | None,
    *,
    timeout_seconds: float | None = None,
) -> Iterator[None]:
    """Share cancellation and the wall-clock deadline with nested tools during the run."""

    context_token = _CURRENT_CANCELLATION.set(token)
    deadline_token = _CURRENT_DEADLINE.set(
        None if timeout_seconds is None else monotonic() + timeout_seconds
    )
    try:
        yield
    finally:
        _CURRENT_DEADLINE.reset(deadline_token)
        _CURRENT_CANCELLATION.reset(context_token)


def raise_if_cancelled() -> None:
    """Stop at a safe boundary if the current run was cancelled or its deadline passed."""

    token = _CURRENT_CANCELLATION.get()
    if token is not None:
        token.raise_if_cancelled()
    deadline = _CURRENT_DEADLINE.get()
    if deadline is not None and monotonic() >= deadline:
        raise RunDeadlineExceededError("run deadline exceeded")


def has_time_to_repeat(started_at: float) -> bool:
    """Use the duration of the first investigation and verification to estimate the time for another pass."""

    raise_if_cancelled()
    deadline = _CURRENT_DEADLINE.get()
    if deadline is None:
        return True
    now = monotonic()
    return deadline - now >= now - started_at


def provider_timeout_seconds(
    cap_seconds: float, *, safety_margin: float = 0.5
) -> float:
    """Return a provider timeout within the remaining turn time."""

    if cap_seconds <= 0 or safety_margin < 0:
        raise ValueError("provider timeout limits must be valid")
    deadline = _CURRENT_DEADLINE.get()
    if deadline is None:
        return cap_seconds
    remaining = deadline - monotonic() - safety_margin
    if remaining <= 0:
        raise RunDeadlineExceededError("run deadline exceeded")
    return min(cap_seconds, remaining)


class RunEventChannel:
    """Connect a single producer and consumer through a bounded queue."""

    def __init__(
        self,
        *,
        token: CancellationToken | None = None,
        max_events: int = MAX_PUBLIC_CHANNEL_ITEMS,
    ) -> None:
        # Allow room for all permitted events and the sentinel even before the consumer starts.
        self._queue: Queue[object] = Queue(maxsize=max_events)
        self.token = token or CancellationToken()
        self._closed = False

    def publish(self, event: Mapping[str, object]) -> None:
        if self._closed:
            raise RuntimeError("run event channel is closed")
        self.token.raise_if_cancelled()
        self._queue.put(dict(event))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._queue.put(_CLOSED)

    def cancel(self) -> None:
        self.token.cancel()
        self.close()

    def __iter__(self) -> Iterator[dict[str, object]]:
        while True:
            item = self._queue.get()
            if item is _CLOSED:
                return
            if isinstance(item, dict):
                yield item
