"""Check SQLite storage of public references and document versions."""

import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.conversation_store import (
    SCHEMA_VERSION,
    ConversationNotFoundError,
    ConversationStore,
)
from rag_app.conversation_writes import _truncate_wal

SNAPSHOT_A = f"snap_{'a' * 32}"
SNAPSHOT_B = f"snap_{'b' * 32}"
DOCUMENT_ID = f"doc_{'c' * 32}"


@dataclass(frozen=True)
class FakeSource:
    document_id: str = DOCUMENT_ID
    title: str = "DS-100 デジタル・ガバメント推進標準ガイドライン"
    publisher: str | None = "デジタル庁"
    source_url: str | None = "https://www.digital.go.jp/resources/standard_guidelines"
    locator: str | None = "p.42"


@dataclass(frozen=True)
class FakeAnswer:
    request_id: str
    standalone_question: str = "DS-100の構成を教えて"
    snapshot_id: str = SNAPSHOT_A
    answer: str = "標準ガイドライン群で構成されます。"
    outcome: str = "answered"
    route: str = "retrieval"
    verifier_status: str = "accept"
    sources: tuple[FakeSource, ...] = (FakeSource(),)
    elapsed_ms: int = 123
    # Keep internal events outside the persistence contract out of the database.
    events: tuple[str, ...] = ("secret raw trace",)


class ConversationStoreTest(unittest.TestCase):
    """Check schemas, transactions and snapshot isolation in a temporary database."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "app" / "history.db"
        self.store = ConversationStore(self.database_path, retention_days=30)
        self.store.initialize()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_initializes_public_schema_and_restricts_database(self) -> None:
        with self.store._connection() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            columns = {row[1] for row in connection.execute("PRAGMA table_info(turns)")}
            foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]

        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(foreign_keys, 1)
        self.assertIn("standalone_question", columns)
        self.assertIn("snapshot_id", columns)
        self.assertNotIn("events", columns)
        self.assertNotIn("trace", columns)
        if os.name == "posix":
            self.assertEqual(self.database_path.stat().st_mode & 0o777, 0o600)

    def test_round_trips_public_source_and_snapshot(self) -> None:
        first = self.store.append_turn(None, "構成は？", FakeAnswer("req_first"))
        second = self.store.append_turn(
            first.conversation_id,
            "その対象は？",
            FakeAnswer("req_second", standalone_question="DS-100の対象は？"),
        )

        detail = self.store.get_conversation(
            first.conversation_id,
            snapshot_id=SNAPSHOT_A,
        )

        assert detail is not None
        self.assertEqual(detail.snapshot_id, SNAPSHOT_A)
        self.assertEqual(detail.turn_count, 2)
        self.assertEqual(detail.turns, (first, second))
        self.assertEqual(detail.turns[0].sources[0].document_id, DOCUMENT_ID)
        self.assertEqual(detail.turns[0].sources[0].publisher, "デジタル庁")
        self.assertEqual(
            detail.turns[0].sources[0].source_url,
            "https://www.digital.go.jp/resources/standard_guidelines",
        )

    def test_filters_and_rejects_cross_snapshot_history(self) -> None:
        first = self.store.append_turn(None, "質問", FakeAnswer("req_first"))

        self.assertEqual(len(self.store.list_conversations(snapshot_id=SNAPSHOT_A)), 1)
        self.assertEqual(self.store.list_conversations(snapshot_id=SNAPSHOT_B), ())
        self.assertIsNone(
            self.store.get_conversation(
                first.conversation_id,
                snapshot_id=SNAPSHOT_B,
            )
        )
        with self.assertRaises(ConversationNotFoundError):
            self.store.append_turn(
                first.conversation_id,
                "別snapshot",
                FakeAnswer("req_other", snapshot_id=SNAPSHOT_B),
            )
        self.assertFalse(
            self.store.delete_conversation(
                first.conversation_id,
                snapshot_id=SNAPSHOT_B,
            )
        )

    def test_persists_only_allowlisted_fields_and_rejects_path_title(self) -> None:
        self.store.append_turn(None, "公開資料を確認", FakeAnswer("req_safe"))
        with closing(sqlite3.connect(self.database_path)) as connection:
            values = connection.execute(
                "SELECT question, answer, sources_json FROM turns"
            ).fetchone()
        serialized = " ".join(values)
        self.assertNotIn("secret raw trace", serialized)
        self.assertNotIn("local_path", serialized)
        self.assertNotIn("sha256", serialized)

        unsafe = FakeAnswer(
            "req_unsafe",
            sources=(FakeSource(title="/private/company/secret.pdf"),),
        )
        with self.assertRaisesRegex(ValueError, "絶対path"):
            self.store.append_turn(None, "危険な参照", unsafe)

    def test_append_is_atomic_and_parallel_sequences_are_complete(self) -> None:
        first = self.store.append_turn(None, "first", FakeAnswer("req_first"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.append_turn(None, "rollback", FakeAnswer("req_first"))

        def append(index: int):
            return self.store.append_turn(
                first.conversation_id,
                f"question {index}",
                FakeAnswer(f"req_parallel_{index}"),
            )

        with ThreadPoolExecutor(max_workers=4) as executor:
            tuple(executor.map(append, range(4)))
        detail = self.store.get_conversation(first.conversation_id)
        assert detail is not None
        self.assertEqual(detail.turn_count, 5)
        self.assertEqual(len(detail.turns), 5)

    def test_delete_cascade_and_retention(self) -> None:
        expired = self.store.append_turn(None, "old", FakeAnswer("req_old"))
        active = self.store.append_turn(None, "new", FakeAnswer("req_new"))
        old_time = (datetime.now(UTC) - timedelta(days=31)).isoformat(
            timespec="microseconds"
        )
        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE conversation_id = ?",
                (old_time, expired.conversation_id),
            )
            connection.commit()

        self.assertEqual(self.store.prune_expired(), 1)
        self.assertIsNone(self.store.get_conversation(expired.conversation_id))
        self.assertTrue(self.store.delete_conversation(active.conversation_id))
        wal_path = self.database_path.with_name(f"{self.database_path.name}-wal")
        self.assertTrue(not wal_path.exists() or wal_path.stat().st_size == 0)
        with closing(sqlite3.connect(self.database_path)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM turns").fetchone()[0]
        self.assertEqual(count, 0)

    def test_checkpoint_failure_does_not_replace_committed_delete(self) -> None:
        class FailingConnection:
            def execute(self, _statement):
                raise sqlite3.OperationalError("database is busy")

        with self.assertLogs("rag_app.conversation_writes", level="WARNING"):
            _truncate_wal(FailingConnection())

    def test_rejects_old_or_future_schema(self) -> None:
        for version in (1, SCHEMA_VERSION + 1):
            path = Path(self.temporary_directory.name) / f"schema-{version}.db"
            with closing(sqlite3.connect(path)) as connection:
                connection.execute(f"PRAGMA user_version = {version}")
            with self.subTest(version=version), self.assertRaises(RuntimeError):
                ConversationStore(path).initialize()


if __name__ == "__main__":
    unittest.main()
