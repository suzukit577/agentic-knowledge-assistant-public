"""Agent実行を秘密情報なしのJSON Linesへ記録する"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Self

from rag_app.trace_projection import summarize_sources, summarize_tool_result
from rag_app.trace_sanitize import make_record

__all__ = [
    "TraceCollector",
    "TraceWriter",
    "emit_trace",
    "summarize_sources",
    "summarize_tool_result",
]


class TraceWriter:
    """指定時だけtrace fileを開き、質問単位のcontextを提供する"""

    def __init__(self, path: Path | None):
        self.path = path
        self._file = None

    def __enter__(self) -> Self:
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._file = self.path.open("w", encoding="utf-8")
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    @contextmanager
    def question(self, question_index: object) -> Iterator[None]:
        """このcontext内のeventへ質問indexを付ける"""

        token = _CURRENT_TRACE.set((self, question_index))
        try:
            yield
        finally:
            _CURRENT_TRACE.reset(token)

    def write(self, question_index: object, event: str, payload: dict) -> None:
        if self._file is None:
            return
        record = make_record(question_index, event, payload)
        self._file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        self._file.flush()


class TraceCollector:
    """質問単位のtraceをmemoryへ保持するWeb用collector"""

    def __init__(self, on_record: Callable[[dict], None] | None = None) -> None:
        self.records: list[dict] = []
        self._on_record = on_record

    @contextmanager
    def question(self, question_index: object) -> Iterator[None]:
        """このcontext内のeventを、このcollectorだけへ記録する"""

        token = _CURRENT_TRACE.set((self, question_index))
        try:
            yield
        finally:
            _CURRENT_TRACE.reset(token)

    def write(self, question_index: object, event: str, payload: dict) -> None:
        """既存file traceと同じsanitize規則でeventを記録する"""

        record = make_record(question_index, event, payload)
        self.records.append(record)
        if self._on_record is not None:
            # Streaming時もsanitize後のrecordだけを次の公開境界へ渡す
            self._on_record(record)


# ContextVarでrequest境界を保ち、並行処理時に別利用者のtraceを混ぜない
_CURRENT_TRACE: ContextVar[tuple[TraceWriter | TraceCollector, object] | None] = (
    ContextVar(
        "agent_trace",
        default=None,
    )
)


def emit_trace(event: str, **payload) -> None:
    """有効な質問traceがあればeventを追記する"""

    current = _CURRENT_TRACE.get()
    if current is None:
        return
    writer, question_index = current
    writer.write(question_index, event, payload)
