"""回答結果と内部記録を、Web APIで公開可能な形へ変換する"""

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
    """Raw traceからallowlist変換した画面用event"""

    stage: EventStage
    status: EventStatus
    label: str
    reason: str | None = None


@dataclass(frozen=True)
class DemoAnswer:
    """Web UIと会話履歴へ渡せる1質問の結果"""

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
    """Traceのdocument IDを公開provenanceに解決し、内部情報を落とす"""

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
        # fallbackは調査した資料と回答根拠を混同させないため参照元を表示しない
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
    """Raw traceから利用者向けの進捗だけを上限付きで選ぶ"""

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
    """内部route名を短い一行へ限定して公開DTOへ載せる"""

    if not isinstance(value, str):
        return None
    text = " ".join(value.split()).strip()
    return text[:max_length] if text else None


def _safe_answer(value: object, max_length: int) -> str | None:
    """表示構造を保ったまま、回答を上限内の公開文字列へ整える"""

    if not isinstance(value, str):
        return None
    # 表や手順の改行は回答形式の一部なので、route名と同じ空白圧縮をしない
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    return text[:max_length] if text else None
