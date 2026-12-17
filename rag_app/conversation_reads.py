"""会話の概要と発言を、同じ資料の版に限定して読み出す"""

from rag_app.conversation_codec import (
    require_positive_integer as _require_positive_integer,
)
from rag_app.conversation_codec import (
    require_text as _require_text,
)
from rag_app.conversation_codec import (
    summary_from_row as _summary_from_row,
)
from rag_app.conversation_codec import (
    turn_from_row as _turn_from_row,
)
from rag_app.conversation_models import (
    ConversationDetail,
    ConversationSummary,
    StoredTurn,
)


class ConversationReadMixin:
    """公開DTOへ変換できる安全化済みrowだけを返す"""

    def list_conversations(
        self,
        limit: int = 50,
        snapshot_id: str | None = None,
    ) -> tuple[ConversationSummary, ...]:
        """更新が新しい順に会話概要を返す"""

        _require_positive_integer(limit, "limit")
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT
                    c.conversation_id,
                    c.title,
                    c.created_at,
                    c.updated_at,
                    COUNT(t.turn_sequence) AS turn_count,
                    c.snapshot_id
                FROM conversations AS c
                LEFT JOIN turns AS t
                    ON t.conversation_id = c.conversation_id
                WHERE (? IS NULL OR c.snapshot_id = ?)
                GROUP BY c.conversation_id
                ORDER BY c.updated_at DESC, c.conversation_id DESC
                LIMIT ?
                """,
                (snapshot_id, snapshot_id, limit),
            ).fetchall()
        return tuple(_summary_from_row(row) for row in rows)

    def get_conversation(
        self,
        conversation_id: str,
        turn_limit: int = 200,
        snapshot_id: str | None = None,
    ) -> ConversationDetail | None:
        """指定会話を古いturn順に返す。見つからない場合はNone"""

        resolved_id = _require_text(conversation_id, "conversation_id")
        _require_positive_integer(turn_limit, "turn_limit")
        with self._connection() as connection:
            # summaryとturnを同じread transactionで読み、並行追記や削除が
            # あってもturn_countと本文を同一snapshotに揃える
            connection.execute("BEGIN")
            try:
                conversation = connection.execute(
                    """
                    SELECT
                        c.conversation_id,
                        c.title,
                        c.created_at,
                        c.updated_at,
                        COUNT(t.turn_sequence) AS turn_count,
                        c.snapshot_id
                    FROM conversations AS c
                    LEFT JOIN turns AS t
                        ON t.conversation_id = c.conversation_id
                    WHERE c.conversation_id = ?
                      AND (? IS NULL OR c.snapshot_id = ?)
                    GROUP BY c.conversation_id
                    """,
                    (resolved_id, snapshot_id, snapshot_id),
                ).fetchone()
                if conversation is None:
                    connection.commit()
                    return None
                turns = connection.execute(
                    """
                    SELECT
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
                    FROM (
                        SELECT
                            turn_sequence,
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
                        FROM turns
                        WHERE conversation_id = ?
                        ORDER BY turn_sequence DESC
                        LIMIT ?
                    )
                    ORDER BY turn_sequence ASC
                    """,
                    (resolved_id, turn_limit),
                ).fetchall()
                connection.commit()
            except Exception:
                connection.rollback()
                raise

        summary = _summary_from_row(conversation)
        return ConversationDetail(
            conversation_id=summary.conversation_id,
            title=summary.title,
            created_at=summary.created_at,
            updated_at=summary.updated_at,
            turn_count=summary.turn_count,
            snapshot_id=summary.snapshot_id,
            turns=tuple(_turn_from_row(row) for row in turns),
        )

    def get_turn(
        self,
        conversation_id: str,
        turn_id: str,
        snapshot_id: str | None = None,
    ) -> StoredTurn | None:
        """会話とturnの両IDが一致する保存済みturnを返す"""

        resolved_conversation_id = _require_text(conversation_id, "conversation_id")
        resolved_turn_id = _require_text(turn_id, "turn_id")
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT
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
                FROM turns
                WHERE conversation_id = ? AND turn_id = ?
                  AND (? IS NULL OR snapshot_id = ?)
                """,
                (
                    resolved_conversation_id,
                    resolved_turn_id,
                    snapshot_id,
                    snapshot_id,
                ),
            ).fetchone()
        # turn IDだけで検索せず、別会話のresource存在を推測できないようにする
        return None if row is None else _turn_from_row(row)
