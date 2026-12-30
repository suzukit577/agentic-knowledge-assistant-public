"""Share the startup document list and process one question at a time."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from math import isfinite
from threading import Lock
from time import monotonic
from uuid import uuid4

from rag_app.answering import RoutingResult
from rag_app.contextualizer import ContextTurn, contextualize_question
from rag_app.conversation_planner import plan_conversation
from rag_app.document_catalog import DocumentCatalog
from rag_app.presentation import DemoAnswer, public_events, to_demo_answer
from rag_app.routing import route_question
from rag_app.run_execution import AnswerReservation
from rag_app.run_stream import CancellationToken, cancellation_scope, raise_if_cancelled
from rag_app.trace import TraceCollector, emit_trace
from rag_app.workspace_models import DocumentWorkspaceSnapshot

MAX_QUESTION_CHARS = 2_000
DEFAULT_MAX_RUN_SECONDS = 180


class InvalidQuestionError(ValueError):
    """The application cannot accept the question."""


class ApplicationBusyError(RuntimeError):
    """Another question holds the lock for serial execution."""


class RagApplication:
    """Share the same snapshot, index and catalog across requests."""

    def __init__(
        self,
        *,
        snapshot: DocumentWorkspaceSnapshot,
        catalog: DocumentCatalog,
        vector_store,
        model,
        baseline_chain,
        model_name: str,
        conversation_model_name: str | None = None,
        index_fingerprint: str,
        conversation_model=None,
        max_run_seconds: float = DEFAULT_MAX_RUN_SECONDS,
    ) -> None:
        self.snapshot = snapshot
        self.catalog = catalog
        self.vector_store = vector_store
        self.model = model
        # Use a small, fast model for intent detection so the first response need not wait for the main model.
        self.conversation_model = conversation_model or model
        self.baseline_chain = baseline_chain
        self.model_name = model_name
        self.conversation_model_name = conversation_model_name or model_name
        self.index_fingerprint = index_fingerprint
        if not isfinite(max_run_seconds) or max_run_seconds <= 0:
            raise ValueError("max_run_secondsには正数を指定してください")
        self.max_run_seconds = max_run_seconds
        # Stateful toolkits are already separate for each request. Process one answer at a time
        # to keep provider load and conversation order predictable in the local demo.
        self._answer_lock = Lock()

    def answer(
        self,
        question: str,
        *,
        request_id: str | None = None,
        history: Sequence[ContextTurn] = (),
    ) -> DemoAnswer:
        """Resolve conversation context into a search query and return a public response."""

        with self.reserve_answer(
            question,
            request_id=request_id,
            history=history,
        ) as reservation:
            return reservation.execute()

    def reserve_answer(
        self,
        question: str,
        *,
        request_id: str | None = None,
        history: Sequence[ContextTurn] = (),
    ) -> AnswerReservation:
        """Validate input and acquire exclusive access before starting the stream."""

        normalized = question.strip()
        if not normalized or len(normalized) > MAX_QUESTION_CHARS:
            raise InvalidQuestionError("質問の文字数が不正です")
        resolved_request_id = request_id or new_request_id()
        if not self._answer_lock.acquire(blocking=False):
            raise ApplicationBusyError("別の質問を処理中です")
        return AnswerReservation(
            question=normalized,
            request_id=resolved_request_id,
            history=tuple(history),
            execute=self._answer_reserved,
            release=self._answer_lock.release,
        )

    def _answer_reserved(
        self,
        normalized: str,
        *,
        request_id: str,
        history: Sequence[ContextTurn],
        on_trace: Callable[[dict], None] | None = None,
        cancellation: CancellationToken | None = None,
    ) -> DemoAnswer:
        """Answer under the acquired lock and check for cancellation at the required boundaries."""

        started_at = monotonic()
        if cancellation is not None:
            cancellation.raise_if_cancelled()
        collector = TraceCollector(on_record=on_trace)
        clarification: str | None = None
        result: RoutingResult | None = None
        standalone_question = normalized
        with (
            collector.question(request_id),
            cancellation_scope(
                cancellation,
                timeout_seconds=self.max_run_seconds,
            ),
        ):
            emit_trace("question_started", snapshot_id=self.snapshot.snapshot_id)
            conversation = plan_conversation(
                normalized,
                self.snapshot,
                self.conversation_model,
            )
            raise_if_cancelled()
            if conversation is not None and conversation.action == "respond":
                # Identify application guidance as a conversational reply without implying documentary support.
                emit_trace("conversation_answered")
                result = RoutingResult(
                    route="assistant_conversation",
                    answer=conversation.message.strip(),
                    reason="資料調査を必要としない会話として応答しました",
                )
            else:
                if conversation is not None:
                    emit_trace(
                        "assistant_preface_ready",
                        message=conversation.message.strip(),
                    )
                contextualized = contextualize_question(normalized, history, self.model)
                raise_if_cancelled()
                if contextualized.needs_clarification:
                    clarification = contextualized.clarification_question
                    emit_trace("clarification_requested")
                else:
                    standalone_question = contextualized.standalone_question
                    result = route_question(
                        standalone_question,
                        snapshot=self.snapshot,
                        vector_store=self.vector_store,
                        model=self.model,
                        baseline_chain=self.baseline_chain,
                    )
                    raise_if_cancelled()
        if cancellation is not None:
            cancellation.raise_if_cancelled()

        elapsed_ms = max(0, round((monotonic() - started_at) * 1_000))
        if clarification is not None:
            return DemoAnswer(
                request_id=request_id,
                standalone_question=normalized,
                snapshot_id=self.snapshot.snapshot_id,
                answer=clarification,
                route="contextualizer_clarification",
                outcome="answered",
                verifier_status="not_run",
                sources=(),
                events=public_events(collector.records),
                elapsed_ms=elapsed_ms,
            )
        if result is None:
            raise RuntimeError("回答処理の状態が不正です")
        return to_demo_answer(
            request_id,
            result,
            collector.records,
            elapsed_ms,
            self.snapshot,
            standalone_question,
        )


def new_request_id() -> str:
    """Return an opaque request ID suitable for display."""

    return f"req_{uuid4().hex}"
