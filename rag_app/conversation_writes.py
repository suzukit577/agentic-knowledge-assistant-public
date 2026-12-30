"""Save answers atomically and delete selected or expired conversations."""

import logging
import sqlite3
from datetime import UTC, datetime, timedelta

from rag_app.conversation_codec import (
    conversation_title as _conversation_title,
)
from rag_app.conversation_codec import (
    datetime_text as _datetime_text,
)
from rag_app.conversation_codec import (
    new_id as _new_id,
)
from rag_app.conversation_codec import (
    require_text as _require_text,
)
from rag_app.conversation_codec import (
    safe_source_locator as _safe_source_locator,
)
from rag_app.conversation_codec import (
    safe_source_title as _safe_source_title,
)
from rag_app.conversation_codec import (
    safe_source_url as _safe_source_url,
)
from rag_app.conversation_codec import (
    serialize_sources as _serialize_sources,
)
from rag_app.conversation_codec import (
    utc_now_text as _utc_now_text,
)
from rag_app.conversation_models import (
    AnswerForStorage,
    ConversationNotFoundError,
    StoredSource,
    StoredTurn,
)

LOGGER = logging.getLogger(__name__)


class ConversationWriteMixin:
    """Keep transactions short and write only successful results after model execution."""

    def append_turn(
        self,
        conversation_id: str | None,
        question: str,
        answer: AnswerForStorage,
    ) -> StoredTurn:
        """Save a successful exchange in the same transaction that creates or updates its conversation."""

        normalized_question = _require_text(question, "question")
        standalone_question = _require_text(
            answer.standalone_question, "answer.standalone_question"
        )
        snapshot_id = _require_text(answer.snapshot_id, "answer.snapshot_id")
        stored_sources = tuple(
            StoredSource(
                document_id=_require_text(source.document_id, "source.document_id"),
                title=_safe_source_title(source.title),
                publisher=(
                    None
                    if source.publisher is None
                    else _require_text(source.publisher, "source.publisher")[:100]
                ),
                source_url=_safe_source_url(source.source_url),
                locator=_safe_source_locator(source.locator),
            )
            for source in answer.sources
        )
        request_id = _require_text(answer.request_id, "answer.request_id")
        answer_text = _require_text(answer.answer, "answer.answer")
        outcome = _require_text(answer.outcome, "answer.outcome")
        route = _require_text(answer.route, "answer.route")
        verifier_status = _require_text(
            answer.verifier_status,
            "answer.verifier_status",
        )
        if (
            not isinstance(answer.elapsed_ms, int)
            or isinstance(answer.elapsed_ms, bool)
            or answer.elapsed_ms < 0
        ):
            raise ValueError("answer.elapsed_msには0以上の整数が必要です")

        resolved_conversation_id = (
            _require_text(conversation_id, "conversation_id")
            if conversation_id is not None
            else _new_id("conv")
        )
        turn_id = _new_id("turn")
        sources_json = _serialize_sources(stored_sources)

        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                # Read the clock after acquiring the write lock so concurrent appends
                # cannot move updated_at backwards.
                created_at = _utc_now_text()
                if conversation_id is None:
                    connection.execute(
                        """
                        INSERT INTO conversations (
                            conversation_id, title, created_at, updated_at, snapshot_id
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            resolved_conversation_id,
                            _conversation_title(normalized_question),
                            created_at,
                            created_at,
                            snapshot_id,
                        ),
                    )
                else:
                    exists = connection.execute(
                        "SELECT snapshot_id FROM conversations WHERE conversation_id = ?",
                        (resolved_conversation_id,),
                    ).fetchone()
                    if exists is None:
                        raise ConversationNotFoundError(resolved_conversation_id)
                    if exists["snapshot_id"] != snapshot_id:
                        # Keep conversations from older snapshots separate from current answer evidence.
                        raise ConversationNotFoundError(resolved_conversation_id)

                connection.execute(
                    """
                    INSERT INTO turns (
                        turn_id,
                        conversation_id,
                        request_id,
                        question,
                        standalone_question,
                        snapshot_id,
                        answer,
                        outcome,
                        route,
                        verifier_status,
                        sources_json,
                        elapsed_ms,
                        created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        turn_id,
                        resolved_conversation_id,
                        request_id,
                        normalized_question,
                        standalone_question,
                        snapshot_id,
                        answer_text,
                        outcome,
                        route,
                        verifier_status,
                        sources_json,
                        answer.elapsed_ms,
                        created_at,
                    ),
                )
                connection.execute(
                    """
                    UPDATE conversations
                    SET updated_at = ?
                    WHERE conversation_id = ?
                    """,
                    (created_at, resolved_conversation_id),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise

        return StoredTurn(
            conversation_id=resolved_conversation_id,
            turn_id=turn_id,
            request_id=request_id,
            question=normalized_question,
            standalone_question=standalone_question,
            snapshot_id=snapshot_id,
            answer=answer_text,
            outcome=outcome,
            route=route,
            verifier_status=verifier_status,
            sources=stored_sources,
            elapsed_ms=answer.elapsed_ms,
            created_at=created_at,
        )

    def delete_conversation(
        self,
        conversation_id: str,
        *,
        snapshot_id: str | None = None,
    ) -> bool:
        """Delete a conversation and its turns and report whether it existed."""

        resolved_id = _require_text(conversation_id, "conversation_id")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = connection.execute(
                    """
                    DELETE FROM conversations
                    WHERE conversation_id = ?
                      AND (? IS NULL OR snapshot_id = ?)
                    """,
                    (resolved_id, snapshot_id, snapshot_id),
                )
                connection.commit()
                if cursor.rowcount > 0:
                    _truncate_wal(connection)
            except Exception:
                connection.rollback()
                raise
        return cursor.rowcount > 0

    def prune_expired(self) -> int:
        """Delete conversations older than the retention period and return the count."""

        if self.retention_days == 0:
            return 0
        cutoff = datetime.now(UTC) - timedelta(days=self.retention_days)
        cutoff_text = _datetime_text(cutoff)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = connection.execute(
                    "DELETE FROM conversations WHERE updated_at < ?",
                    (cutoff_text,),
                )
                connection.commit()
                if cursor.rowcount > 0:
                    _truncate_wal(connection)
            except Exception:
                connection.rollback()
                raise
        return cursor.rowcount


def _truncate_wal(connection) -> None:
    """Limit how long deleted text remains in the WAL during normal operation."""

    try:
        row = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    except sqlite3.Error:
        # The deletion has committed. A checkpoint failure must preserve its success response.
        LOGGER.warning("Conversation WAL checkpoint failed")
        return
    if row is None:
        LOGGER.warning("Conversation WAL checkpoint returned no status")
        return
    busy, _log_frames, _checkpointed_frames = row
    if busy:
        # Report the committed deletion as successful and log only a fixed diagnostic.
        LOGGER.warning("Conversation WAL checkpoint remained busy")
