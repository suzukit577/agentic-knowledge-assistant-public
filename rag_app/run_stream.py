"""同期RAGとHTTP streamの間でeventと中止要求を安全に受け渡す"""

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
    """利用者中止または切断を安全な処理境界で通知する"""


class RunDeadlineExceededError(RuntimeError):
    """Turn全体の処理時間上限に達したことを通知する"""


class CancellationToken:
    """Threadを強制停止せず、次の境界で処理を終えるためのtoken"""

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
    """同じrunの中止tokenとwall-clock deadlineを深いtool層へ共有する"""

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
    """現在のrunに中止要求または期限超過があれば安全な境界で停止する"""

    token = _CURRENT_CANCELLATION.get()
    if token is not None:
        token.raise_if_cancelled()
    deadline = _CURRENT_DEADLINE.get()
    if deadline is not None and monotonic() >= deadline:
        raise RunDeadlineExceededError("run deadline exceeded")


def has_time_to_repeat(started_at: float) -> bool:
    """初回の調査と検証に要した時間を、同じ処理をもう一度行う際の目安にする"""

    raise_if_cancelled()
    deadline = _CURRENT_DEADLINE.get()
    if deadline is None:
        return True
    now = monotonic()
    return deadline - now >= now - started_at


def provider_timeout_seconds(
    cap_seconds: float, *, safety_margin: float = 0.5
) -> float:
    """現在のTurn残時間内に収まる1回のprovider timeoutを返す"""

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
    """一つのproducerとconsumerをbounded queueで接続する"""

    def __init__(
        self,
        *,
        token: CancellationToken | None = None,
        max_events: int = MAX_PUBLIC_CHANNEL_ITEMS,
    ) -> None:
        # Consumer開始前でも公開contract上の最大eventとsentinelを保持できる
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
