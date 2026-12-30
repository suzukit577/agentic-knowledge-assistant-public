"""Persist only public conversation history fields in SQLite."""

import os
from pathlib import Path

from rag_app.conversation_codec import (
    chmod_best_effort as _chmod_best_effort,
)
from rag_app.conversation_codec import (
    restrict_database_files as _restrict_database_files,
)
from rag_app.conversation_db import SCHEMA_VERSION, ConversationDatabaseMixin
from rag_app.conversation_models import (
    AnswerForStorage,
    ConversationDetail,
    ConversationNotFoundError,
    ConversationSummary,
    StoredSource,
    StoredTurn,
)
from rag_app.conversation_reads import ConversationReadMixin
from rag_app.conversation_writes import ConversationWriteMixin
from rag_app.settings import ROOT

DEFAULT_DATABASE_PATH = ROOT / "data" / "app" / "public_chat_history.sqlite3"
DEFAULT_RETENTION_DAYS = 30
DEFAULT_BUSY_TIMEOUT_MS = 5_000


class ConversationStore(
    ConversationWriteMixin,
    ConversationReadMixin,
    ConversationDatabaseMixin,
):
    """Store conversation history in a local SQLite database."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
    ) -> None:
        if (
            not isinstance(retention_days, int)
            or isinstance(retention_days, bool)
            or retention_days < 0
        ):
            raise ValueError("retention_daysには0以上の整数を指定してください")
        if (
            not isinstance(busy_timeout_ms, int)
            or isinstance(busy_timeout_ms, bool)
            or busy_timeout_ms <= 0
        ):
            raise ValueError("busy_timeout_msには1以上の整数を指定してください")

        self.database_path = Path(database_path).expanduser()
        self.retention_days = retention_days
        self.busy_timeout_ms = busy_timeout_ms

    def initialize(self) -> None:
        """Prepare the database directory, schema and retention policy at startup."""

        parent_already_existed = self.database_path.parent.exists()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        # Keep permissions on existing custom parent directories such as /tmp unchanged.
        # Restrict only directories created here and the dedicated default directory.
        if not parent_already_existed or self.database_path == DEFAULT_DATABASE_PATH:
            _chmod_best_effort(self.database_path.parent, 0o700)
        with self._connection() as connection:
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    "会話履歴DBのschema versionがこのアプリより新しいため開けません"
                )
            if version not in {0, SCHEMA_VERSION}:
                # Keep earlier competition history out of the current evidence snapshot.
                raise RuntimeError("会話履歴DBは現行の公開schemaと互換性がありません")
            if version == 0:
                self._migrate_from_empty(connection)
        _restrict_database_files(self.database_path)
        self.prune_expired()


def create_conversation_store(
    database_path: str | Path | None = None,
    *,
    retention_days: int | None = None,
) -> ConversationStore:
    """Create the history store from environment settings or safe defaults."""

    configured_path = database_path
    if configured_path is None:
        configured_path = os.getenv("RAG_CHAT_DB_PATH") or DEFAULT_DATABASE_PATH
    resolved_path = Path(configured_path).expanduser()
    if not resolved_path.is_absolute():
        resolved_path = ROOT / resolved_path

    configured_retention = retention_days
    if configured_retention is None:
        raw_retention = os.getenv("RAG_CHAT_RETENTION_DAYS")
        if raw_retention is None:
            configured_retention = DEFAULT_RETENTION_DAYS
        else:
            try:
                configured_retention = int(raw_retention)
            except ValueError as error:
                raise ValueError(
                    "RAG_CHAT_RETENTION_DAYSには0以上の整数を指定してください"
                ) from error

    return ConversationStore(
        resolved_path,
        retention_days=configured_retention,
    )


__all__ = [
    "AnswerForStorage",
    "ConversationDetail",
    "ConversationNotFoundError",
    "ConversationStore",
    "ConversationSummary",
    "StoredSource",
    "StoredTurn",
    "create_conversation_store",
]
