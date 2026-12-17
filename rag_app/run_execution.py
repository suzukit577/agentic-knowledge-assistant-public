"""Application lockを回答処理の開始前から終了まで所有する"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Self

from rag_app.contextualizer import ContextTurn

if TYPE_CHECKING:
    from rag_app.presentation import DemoAnswer
    from rag_app.run_stream import CancellationToken


class AnswerReservation:
    """HTTP header送信前に確保し、実行後は必ず解放する一回限りの権利"""

    def __init__(
        self,
        *,
        question: str,
        request_id: str,
        history: Sequence[ContextTurn],
        execute: Callable[..., DemoAnswer],
        release: Callable[[], None],
    ) -> None:
        self.question = question
        self.request_id = request_id
        self.history = history
        self._execute = execute
        self._release = release
        self._used = False
        self._closed = False

    def execute(
        self,
        *,
        on_trace: Callable[[dict], None] | None = None,
        cancellation: CancellationToken | None = None,
    ) -> DemoAnswer:
        """予約済みの1回答だけを実行し、二重実行を拒否する"""

        if self._used or self._closed:
            raise RuntimeError("answer reservation is not executable")
        self._used = True
        return self._execute(
            self.question,
            request_id=self.request_id,
            history=self.history,
            on_trace=on_trace,
            cancellation=cancellation,
        )

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._release()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
