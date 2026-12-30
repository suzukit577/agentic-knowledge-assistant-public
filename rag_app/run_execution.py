"""Hold the application lock from before answer generation until it finishes."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Self

from rag_app.contextualizer import ContextTurn

if TYPE_CHECKING:
    from rag_app.presentation import DemoAnswer
    from rag_app.run_stream import CancellationToken


class AnswerReservation:
    """Reserve one run before sending HTTP headers and release it after execution."""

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
        """Run the reserved answer once and reject duplicate execution."""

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
