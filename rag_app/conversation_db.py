"""Manage SQLite connection settings and schema upgrades."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from rag_app.conversation_codec import (
    restrict_database_files as _restrict_database_files,
)

SCHEMA_VERSION = 2


class ConversationDatabaseMixin:
    """Open a separate connection for each operation and close it within the same thread."""

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(
            self.database_path,
            timeout=self.busy_timeout_ms / 1_000,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        try:
            connection.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms}")
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA secure_delete = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            yield connection
        finally:
            connection.close()
            _restrict_database_files(self.database_path)

    @staticmethod
    def _migrate_from_empty(connection: sqlite3.Connection) -> None:
        # Avoid the implicit commit in executescript. Update the schema and version together
        # so a partial failure cannot leave a version-zero database.
        connection.execute("BEGIN IMMEDIATE")
        try:
            connection.execute(
                """
                CREATE TABLE conversations (
                    conversation_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL
                ) STRICT
                """
            )
            connection.execute(
                """
                CREATE TABLE turns (
                    turn_sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    turn_id TEXT NOT NULL UNIQUE,
                    conversation_id TEXT NOT NULL,
                    request_id TEXT NOT NULL UNIQUE,
                    question TEXT NOT NULL,
                    standalone_question TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    outcome TEXT NOT NULL
                        CHECK (outcome IN ('answered', 'fallback')),
                    route TEXT NOT NULL,
                    verifier_status TEXT NOT NULL CHECK (
                        verifier_status IN (
                            'accept',
                            'revised',
                            'deterministic_tool_answer',
                            'deterministic_absence',
                            'reject',
                            'not_run'
                        )
                    ),
                    sources_json TEXT NOT NULL,
                    elapsed_ms INTEGER NOT NULL CHECK (elapsed_ms >= 0),
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(conversation_id)
                        ON DELETE CASCADE
                ) STRICT
                """
            )
            connection.execute(
                """
                CREATE INDEX turns_conversation_sequence_idx
                    ON turns(conversation_id, turn_sequence)
                """
            )
            connection.execute(
                """
                CREATE INDEX conversations_updated_idx
                    ON conversations(updated_at DESC)
                """
            )
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
