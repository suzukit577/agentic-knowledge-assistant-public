"""起動時に確定した文書一覧を共有し、質問を1件ずつ処理する"""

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
    """Application境界で質問を受理できない場合に送出する"""


class ApplicationBusyError(RuntimeError):
    """別質問の処理中で直列実行lockを取得できない場合に送出する"""


class RagApplication:
    """同じsnapshot・index・catalogを全requestで共有する"""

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
        # 短い意図判定は高速な小型modelへ分け、最初の応答で主回答modelを待たせない
        self.conversation_model = conversation_model or model
        self.baseline_chain = baseline_chain
        self.model_name = model_name
        self.conversation_model_name = conversation_model_name or model_name
        self.index_fingerprint = index_fingerprint
        if not isfinite(max_run_seconds) or max_run_seconds <= 0:
            raise ValueError("max_run_secondsには正数を指定してください")
        self.max_run_seconds = max_run_seconds
        # Stateful toolkitをrequest間で共有しない現構成でも、local demoはprovider
        # 負荷と会話順序を明瞭にするため1回答ずつ実行する
        self._answer_lock = Lock()

    def answer(
        self,
        question: str,
        *,
        request_id: str | None = None,
        history: Sequence[ContextTurn] = (),
    ) -> DemoAnswer:
        """会話文脈を検索質問へ直し、安全な公開DTOを返す"""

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
        """Stream開始前に入力と排他制御を確定する"""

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
        """取得済みlockの内側で回答し、必要な境界で中止を確認する"""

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
                # アプリ自身の案内は資料根拠を装わず、会話promptの応答として区別する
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
    """利用者へ提示できるopaque request IDを返す"""

    return f"req_{uuid4().hex}"
