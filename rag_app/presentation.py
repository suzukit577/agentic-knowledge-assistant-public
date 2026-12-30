"""Convert answers and internal records to public web responses."""

from dataclasses import dataclass
from typing import Literal

from rag_app.answering import RoutingResult
from rag_app.public_activity import describe_activity, project_trace_activity
from rag_app.settings import UNKNOWN_ANSWER
from rag_app.source_projection import extract_sources
from rag_app.workspace_models import (
    DocumentWorkspaceSnapshot,
    PublicSource,
)

MAX_PUBLIC_EVENTS = 50

EventStage = Literal[
    "context",
    "planning",
    "acting",
    "observing",
    "grading",
    "verification",
    "answer",
]
EventStatus = Literal["started", "completed", "failed"]
AnswerOutcome = Literal["answered", "fallback"]


@dataclass(frozen=True)
class DemoEvent:
    """Display event built from allowed trace fields."""

    stage: EventStage
    status: EventStatus
    label: str
    reason: str | None = None


@dataclass(frozen=True)
class DemoAnswer:
    """Single-question result for the web UI and conversation history."""

    request_id: str
    standalone_question: str
    snapshot_id: str
    answer: str
    route: str
    outcome: AnswerOutcome
    verifier_status: str
    sources: tuple[PublicSource, ...]
    events: tuple[DemoEvent, ...]
    elapsed_ms: int


def to_demo_answer(
    request_id: str,
    result: RoutingResult,
    records: list[dict],
    elapsed_ms: int,
    snapshot: DocumentWorkspaceSnapshot,
    standalone_question: str,
) -> DemoAnswer:
    """Resolve trace document IDs to public provenance and discard internal details."""

    outcome: AnswerOutcome = (
        "fallback" if result.answer.strip() == UNKNOWN_ANSWER else "answered"
    )
    return DemoAnswer(
        request_id=request_id,
        standalone_question=standalone_question,
        snapshot_id=snapshot.snapshot_id,
        answer=_safe_answer(result.answer, 20_000) or UNKNOWN_ANSWER,
        route=_safe_text(result.route, 80) or "unknown",
        outcome=outcome,
        verifier_status=_verifier_status(records),
        # Omit citations on fallback so inspected documents cannot be mistaken for supporting evidence.
        sources=(
            ()
            if outcome == "fallback"
            else extract_sources(
                records,
                snapshot,
                allowed_document_ids=(
                    None if result.source_ids is None else set(result.source_ids)
                ),
                allowed_evidence_ids=(
                    None if result.evidence_ids is None else set(result.evidence_ids)
                ),
            )
        ),
        events=public_events(records),
        elapsed_ms=elapsed_ms,
    )


def public_events(records: list[dict]) -> tuple[DemoEvent, ...]:
    """Select a limited number of user-facing progress events from the raw trace."""

    events = [event for record in records if (event := _public_event(record))]
    return tuple(events[:MAX_PUBLIC_EVENTS])


def _verifier_status(records: list[dict]) -> str:
    allowed = {
        "accept",
        "revised",
        "deterministic_tool_answer",
        "deterministic_absence",
    }
    for record in reversed(records):
        if record.get("event") == "verifier_finished":
            status = record.get("status")
            return status if status in allowed else "not_run"
        if record.get("event") == "verifier_rejected":
            return "reject"
    return "not_run"


def _public_event(record: dict) -> DemoEvent | None:
    activity = project_trace_activity(record)
    if activity is None:
        return None
    label, reason = describe_activity(activity)
    return DemoEvent(activity.stage, activity.status, label, reason)


def _safe_text(value: object, max_length: int) -> str | None:
    """Constrain internal route names to a short single line in the public response."""

    if not isinstance(value, str):
        return None
    text = " ".join(value.split()).strip()
    return text[:max_length] if text else None


def _safe_answer(value: object, max_length: int) -> str | None:
    """Limit answer length while preserving its display structure."""

    if not isinstance(value, str):
        return None
    # Preserve line breaks in tables and procedures instead of collapsing whitespace as for route names.
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    return text[:max_length] if text else None
