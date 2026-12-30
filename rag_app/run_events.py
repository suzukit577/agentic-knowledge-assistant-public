"""Convert internal traces into minimal stream events for the UI."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Literal

from rag_app.public_activity import PublicActivity, describe_activity
from rag_app.workspace_models import PublicSource

PROTOCOL_VERSION = "3"
MAX_PUBLIC_PROGRESS_EVENTS = 64
MAX_PUBLIC_ANSWER_DELTAS = 16
# Keep accepted, preface, answer and terminal events outside progress limits.
MAX_PUBLIC_CHANNEL_ITEMS = MAX_PUBLIC_PROGRESS_EVENTS + MAX_PUBLIC_ANSWER_DELTAS + 4

RunEventType = Literal[
    "run.accepted",
    "assistant.preface",
    "stage.updated",
    "source.discovered",
    "answer.delta",
    "turn.completed",
    "run.failed",
]
RunStage = Literal[
    "context",
    "planning",
    "acting",
    "observing",
    "grading",
    "verification",
    "answer",
]
RunStatus = Literal["started", "completed", "failed"]

_SAFE_FAILURE_MESSAGES = {
    "cancelled": "Search stopped.",
    "timeout": "The request timed out. Narrow your question and try again.",
    "provider_error": "Could not reach the model provider. Try again later.",
    "tool_error": "Could not finish checking the documents.",
    "invalid_stream": "The response stream was incomplete or invalid.",
    "internal_error": "Could not generate an answer. Try again later.",
}


@dataclass(frozen=True)
class PublicRunEvent:
    """Stream event restricted to fields in the public contract."""

    request_id: str
    sequence: int
    timestamp: str
    type: RunEventType
    payload: Mapping[str, object]

    def as_dict(self) -> dict[str, object]:
        """Return a flat mapping ready for JSON serialization by the transport."""

        return {
            "protocol_version": PROTOCOL_VERSION,
            "request_id": self.request_id,
            "sequence": self.sequence,
            "timestamp": self.timestamp,
            "type": self.type,
            **self.payload,
        }


class PublicEventBuilder:
    """Manage event order, limits and termination in one factory."""

    def __init__(
        self,
        request_id: str,
        *,
        max_progress_events: int = MAX_PUBLIC_PROGRESS_EVENTS,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.request_id = request_id
        self.max_progress_events = max_progress_events
        self._now = now or (lambda: datetime.now(UTC))
        self._sequence = 0
        self._progress_event_count = 0
        self._terminal = False

    def accepted(self, conversation_id: str | None) -> PublicRunEvent:
        return self._required("run.accepted", {"conversation_id": conversation_id})

    def preface(self, message: str) -> PublicRunEvent:
        """Limit generated prose to a short temporary message."""

        normalized = " ".join(message.split()).strip()
        if not normalized or len(normalized) > 240:
            raise ValueError("assistant preface must contain 1 to 240 characters")

        return self._required(
            "assistant.preface",
            {"message": normalized},
        )

    def stage(
        self,
        stage: RunStage,
        status: RunStatus,
        label_key: str,
        reason_key: str | None = None,
        count: int | None = None,
    ) -> PublicRunEvent | None:
        label, reason = describe_activity(
            PublicActivity(stage, status, label_key, reason_key, count)
        )
        payload: dict[str, object] = {
            "stage": stage,
            "status": status,
            "label": label,
        }
        if reason is not None:
            payload["reason"] = reason
        return self._progress(
            "stage.updated",
            payload,
        )

    def source(self, source: PublicSource) -> PublicRunEvent | None:
        return self._progress("source.discovered", {"source": asdict(source)})

    def answer_delta(self, delta: str) -> PublicRunEvent:
        if not delta:
            raise ValueError("answer delta must not be empty")
        return self._required("answer.delta", {"delta": delta})

    def completed(
        self,
        turn: Mapping[str, object],
        resource_url: str,
    ) -> PublicRunEvent:
        return self._terminal_event(
            "turn.completed",
            {"turn": dict(turn), "resource_url": resource_url},
        )

    def failed(
        self,
        code: str,
        _message: str,
        retryable: bool,
    ) -> PublicRunEvent:
        message = _SAFE_FAILURE_MESSAGES.get(
            code, _SAFE_FAILURE_MESSAGES["internal_error"]
        )
        safe_code = code if code in _SAFE_FAILURE_MESSAGES else "internal_error"
        return self._terminal_event(
            "run.failed",
            {"code": safe_code, "message": message, "retryable": retryable},
        )

    def _progress(
        self,
        event_type: RunEventType,
        payload: Mapping[str, object],
    ) -> PublicRunEvent | None:
        if self._terminal:
            raise RuntimeError("terminal event has already been emitted")
        if self._progress_event_count >= self.max_progress_events:
            return None
        self._progress_event_count += 1
        return self._new_event(event_type, payload)

    def _required(
        self,
        event_type: RunEventType,
        payload: Mapping[str, object],
    ) -> PublicRunEvent:
        """Separate required protocol events from the limit on progress updates."""

        if self._terminal:
            raise RuntimeError("terminal event has already been emitted")
        return self._new_event(event_type, payload)

    def _terminal_event(
        self,
        event_type: RunEventType,
        payload: Mapping[str, object],
    ) -> PublicRunEvent:
        if self._terminal:
            raise RuntimeError("terminal event has already been emitted")
        self._terminal = True
        return self._new_event(event_type, payload)

    def _new_event(
        self,
        event_type: RunEventType,
        payload: Mapping[str, object],
    ) -> PublicRunEvent:
        self._sequence += 1
        return PublicRunEvent(
            request_id=self.request_id,
            sequence=self._sequence,
            timestamp=self._now().isoformat(timespec="milliseconds"),
            type=event_type,
            payload=dict(payload),
        )
