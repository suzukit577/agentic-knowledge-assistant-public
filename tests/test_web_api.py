"""Check public corpus REST response shapes, history and error boundaries."""

import hashlib
import sqlite3
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from rag_app.application import ApplicationBusyError
from rag_app.contextualizer import ContextTurn
from rag_app.conversation_store import ConversationStore
from rag_app.document_catalog import DocumentCatalog
from rag_app.presentation import DemoAnswer, DemoEvent
from rag_app.web.api import create_app
from rag_app.web.request_security import MAX_REQUEST_BODY_BYTES
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
    PublicSource,
)

SNAPSHOT_ID = f"snap_{'a' * 32}"
DOCUMENT_ID = f"doc_{'b' * 32}"
SOURCE_URL = "https://www.digital.go.jp/assets/guide.pdf"
LICENSE_URL = "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0"


class FakeApplication:
    """Record questions received through REST and public answers."""

    model_name = "test-model"
    index_fingerprint = "f" * 64
    max_run_seconds = 180.0

    def __init__(self, snapshot: DocumentWorkspaceSnapshot) -> None:
        self.snapshot = snapshot
        self.catalog = DocumentCatalog(snapshot)
        self.questions: list[tuple[str, tuple[ContextTurn, ...]]] = []
        self.error: Exception | None = None

    def answer(
        self,
        question: str,
        *,
        request_id: str,
        history: tuple[ContextTurn, ...] = (),
    ) -> DemoAnswer:
        self.questions.append((question, history))
        if self.error is not None:
            raise self.error
        return DemoAnswer(
            request_id=request_id,
            standalone_question=question,
            snapshot_id=self.snapshot.snapshot_id,
            answer="標準ガイドライン群で構成されます。",
            route="retrieval",
            outcome="answered",
            verifier_status="accept",
            sources=(
                PublicSource(
                    document_id=DOCUMENT_ID,
                    title="公開ガイド",
                    publisher="デジタル庁",
                    source_url=SOURCE_URL,
                    locator="page 2",
                ),
            ),
            events=(DemoEvent("answer", "completed", "検証済み回答を作成"),),
            elapsed_ms=12,
        )


class WebApiTest(unittest.TestCase):
    """Check the public wire contract and conversations within a shared snapshot."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        root = Path(self.temporary_directory.name)
        source = root / "guide.pdf"
        source.write_bytes(b"public test document")
        self.source = source
        record = DocumentRecord(
            document_id=DOCUMENT_ID,
            snapshot_id=SNAPSHOT_ID,
            local_path=source.resolve(),
            relative_path=Path("guide.pdf"),
            title="公開ガイド",
            collection="digital-agency-guidelines",
            role="guideline",
            extension=".pdf",
            media_type="application/pdf",
            sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            capabilities=frozenset(
                {
                    DocumentCapability.SEMANTIC_SEARCH,
                    DocumentCapability.TEXT_INSPECTION,
                }
            ),
            publisher="デジタル庁",
            source_url=SOURCE_URL,
            license_name="PDL1.0",
            license_url=LICENSE_URL,
        )
        self.snapshot = DocumentWorkspaceSnapshot(
            snapshot_id=SNAPSHOT_ID,
            created_at="2026-10-04T00:00:00Z",
            documents=(record,),
            user_root_fingerprint="0" * 64,
        )
        self.application = FakeApplication(self.snapshot)
        self.store = ConversationStore(root / "history.db", retention_days=0)
        self.frontend_dir = root / "missing-dist"

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def create_api(self):
        return create_app(
            self.application,
            conversation_store=self.store,
            frontend_dir=self.frontend_dir,
            allowed_hosts=frozenset({"127.0.0.1", "localhost", "::1", "testserver"}),
            allowed_client_names=frozenset({"testclient"}),
        )

    def test_health_catalog_and_turn_return_public_provenance(self) -> None:
        with TestClient(self.create_api()) as client:
            health = client.get("/api/health")
            catalog = client.get(
                "/api/v1/documents",
                params={"collection": "digital-agency-guidelines", "role": "guideline"},
            )
            turn = client.post(
                "/api/v1/conversations",
                json={"question": "ガイドの構成は？"},
            )

        self.assertEqual(
            health.json(),
            {
                "status": "ready",
                "model": "test-model",
                "snapshot_id": SNAPSHOT_ID,
                "index_fingerprint": "f" * 64,
                "document_count": 1,
                "stale_document_count": 0,
                "answer_timeout_seconds": 180.0,
            },
        )
        item = catalog.json()["items"][0]
        self.assertEqual(item["collection"], "digital-agency-guidelines")
        self.assertEqual(item["role"], "guideline")
        self.assertEqual(item["publisher"], "デジタル庁")
        self.assertEqual(item["license_url"], LICENSE_URL)
        self.assertNotIn("project_name", catalog.text)
        self.assertNotIn("local_path", catalog.text)
        source = turn.json()["sources"][0]
        self.assertEqual(source["document_id"], DOCUMENT_ID)
        self.assertEqual(source["title"], "公開ガイド")
        self.assertEqual(source["source_url"], SOURCE_URL)
        self.assertEqual(turn.headers["cache-control"], "no-store")

    def test_health_reports_document_changed_after_startup(self) -> None:
        self.source.write_bytes(b"updated document")

        with TestClient(self.create_api()) as client:
            health = client.get("/api/health")

        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["stale_document_count"], 1)

    def test_conversation_round_trip_uses_only_current_snapshot(self) -> None:
        with TestClient(self.create_api()) as client:
            first = client.post(
                "/api/v1/conversations",
                json={"question": "概要は？"},
            )
            conversation_id = first.json()["conversation_id"]
            second = client.post(
                f"/api/v1/conversations/{conversation_id}/turns",
                json={"question": "その対象は？"},
            )
            detail = client.get(f"/api/v1/conversations/{conversation_id}")
            listed = client.get("/api/v1/conversations")
            turn = client.get(second.headers["location"])

        self.assertEqual(second.status_code, 201)
        self.assertEqual(
            self.application.questions[1][1][0].source_titles, ("公開ガイド",)
        )
        self.assertEqual(detail.json()["snapshot_id"], SNAPSHOT_ID)
        self.assertEqual(len(detail.json()["turns"]), 2)
        self.assertEqual(detail.json()["turns"][0]["events"], [])
        self.assertEqual(listed.json()["conversations"][0]["turn_count"], 2)
        self.assertEqual(turn.json()["turn_id"], second.json()["turn_id"])

    def test_fixed_web_replies_are_stored_in_english(self) -> None:
        """Distinguish incomplete searches from exhaustive searches with no matches across initial and restored views."""

        for key, outcome, status, text, expected in (
            ("a", "fallback", "reject", "根拠不足", "I could not find enough evidence"),
            (
                "b",
                "answered",
                "deterministic_absence",
                "該当なし",
                "No matching documents found.",
            ),
        ):
            with self.subTest(status=status), TestClient(self.create_api()) as client:
                answer = replace(
                    self.application.answer(
                        "Any matching documents?", request_id=f"req_{key * 32}"
                    ),
                    outcome=outcome,
                    verifier_status=status,
                    answer=text,
                    sources=(),
                )
                with patch.object(self.application, "answer", return_value=answer):
                    response = client.post(
                        "/api/v1/conversations",
                        json={"question": "Any matching documents?"},
                    )
                self.assertEqual(response.status_code, 201)
                created = response.json()
                self.assertTrue(created["answer"].startswith(expected))
                self.assertEqual(created["outcome"], outcome)
                self.assertEqual(
                    client.get(response.headers["location"]).json()["answer"],
                    created["answer"],
                )

    def test_invalid_unavailable_and_internal_errors_are_safe(self) -> None:
        api = self.create_api()
        with TestClient(api) as client:
            invalid = client.post(
                "/api/v1/conversations",
                json={"question": " ", "unknown": True},
            )
            self.application.error = ApplicationBusyError("private detail")
            busy = client.post(
                "/api/v1/conversations",
                json={"question": "質問"},
            )
            self.application.error = RuntimeError("/Users/example secret-key")
            failed = client.post(
                "/api/v1/conversations",
                json={"question": "質問"},
            )

        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(busy.status_code, 409)
        self.assertEqual(failed.status_code, 500)
        self.assertEqual(invalid.json()["message"], "Check your input and try again.")
        self.assertIn("Wait for the current question", busy.json()["message"])
        self.assertIn("Could not generate an answer", failed.json()["message"])
        self.assertNotIn("private detail", busy.text)
        self.assertNotIn("/Users", failed.text)
        self.assertNotIn("secret-key", failed.text)

        with patch(
            "rag_app.web.api.build_rag_application",
            side_effect=RuntimeError("private startup"),
        ):
            unavailable_api = create_app(
                conversation_store=ConversationStore(
                    Path(self.temporary_directory.name) / "other.db"
                ),
                frontend_dir=self.frontend_dir,
                allowed_hosts=frozenset(
                    {"127.0.0.1", "localhost", "::1", "testserver"}
                ),
                allowed_client_names=frozenset({"testclient"}),
            )
            with TestClient(unavailable_api) as client:
                unavailable = client.get("/api/health")
        self.assertEqual(unavailable.status_code, 503)
        self.assertNotIn("private startup", unavailable.text)

    def test_unknown_resources_and_delete_follow_rest_contract(self) -> None:
        with TestClient(self.create_api()) as client:
            unknown = client.post(
                f"/api/v1/conversations/conv_{'0' * 32}/turns",
                json={"question": "質問"},
            )
            first = client.post(
                "/api/v1/conversations",
                json={"question": "概要は？"},
            ).json()
            deleted = client.delete(f"/api/v1/conversations/{first['conversation_id']}")
            missing = client.get(f"/api/v1/conversations/{first['conversation_id']}")

        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.json()["code"], "conversation_not_found")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(missing.status_code, 404)

    def test_inactive_snapshot_conversation_can_be_listed_and_deleted(self) -> None:
        with TestClient(self.create_api()) as client:
            created = client.post(
                "/api/v1/conversations",
                json={"question": "概要は？"},
            ).json()
            connection = sqlite3.connect(self.store.database_path)
            try:
                connection.execute(
                    "UPDATE conversations SET snapshot_id = ? WHERE conversation_id = ?",
                    (f"snap_{'9' * 32}", created["conversation_id"]),
                )
                connection.commit()
            finally:
                connection.close()

            current = client.get("/api/v1/conversations")
            all_snapshots = client.get(
                "/api/v1/conversations",
                params={"include_inactive": True},
            )
            deleted = client.delete(
                f"/api/v1/conversations/{created['conversation_id']}"
            )

        self.assertEqual(current.json()["conversations"], [])
        self.assertEqual(
            all_snapshots.json()["conversations"][0]["conversation_id"],
            created["conversation_id"],
        )
        self.assertEqual(deleted.status_code, 204)

    def test_openapi_contains_only_resource_oriented_contract(self) -> None:
        with TestClient(self.create_api()) as client:
            paths = client.get("/openapi.json").json()["paths"]

        self.assertEqual(
            set(paths),
            {
                "/api/health",
                "/api/v1/conversations",
                "/api/v1/conversations/{conversation_id}",
                "/api/v1/conversations/{conversation_id}/turns",
                "/api/v1/conversations/{conversation_id}/turns/{turn_id}",
                "/api/v1/documents",
            },
        )

    def test_rejects_untrusted_host_and_browser_origin(self) -> None:
        with TestClient(self.create_api()) as client:
            untrusted_host = client.get(
                "/api/health",
                headers={"host": "attacker.example"},
            )
            untrusted_origin = client.post(
                "/api/v1/conversations",
                headers={"origin": "https://attacker.example"},
                json={"question": "概要は？"},
            )
            trusted_origin = client.post(
                "/api/v1/conversations",
                headers={"origin": "http://127.0.0.1:5173"},
                json={"question": "概要は？"},
            )
        with TestClient(
            self.create_api(),
            client=("203.0.113.10", 50000),
        ) as remote_client:
            remote = remote_client.get(
                "/api/health",
                headers={"host": "127.0.0.1"},
            )

        self.assertEqual(untrusted_host.status_code, 400)
        self.assertEqual(untrusted_host.json()["code"], "invalid_request")
        self.assertEqual(untrusted_origin.status_code, 403)
        self.assertEqual(untrusted_origin.json()["code"], "forbidden_origin")
        self.assertEqual(trusted_origin.status_code, 201)
        self.assertEqual(remote.status_code, 403)
        self.assertEqual(remote.json()["code"], "forbidden_client")

    def test_production_defaults_do_not_trust_test_client_names(self) -> None:
        """Reject connections under production settings without an explicit test identifier."""

        api = create_app(
            self.application,
            conversation_store=self.store,
            frontend_dir=self.frontend_dir,
        )
        with TestClient(api) as client:
            response = client.get("/api/health")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "forbidden_client")

    def test_rejects_request_body_before_json_validation(self) -> None:
        oversized = "x" * (MAX_REQUEST_BODY_BYTES + 1)
        with TestClient(self.create_api()) as client:
            response = client.post(
                "/api/v1/conversations",
                content=oversized,
                headers={"content-type": "application/json"},
            )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["code"], "request_too_large")
        self.assertNotIn(oversized, response.text)


if __name__ == "__main__":
    unittest.main()
