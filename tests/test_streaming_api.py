"""Verify stream framing, event order and turn persistence boundaries."""

import hashlib
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from rag_app.application import ApplicationBusyError
from rag_app.conversation_store import ConversationStore
from rag_app.document_catalog import DocumentCatalog
from rag_app.presentation import DemoAnswer, DemoEvent
from rag_app.run_events import PublicEventBuilder
from rag_app.run_stream import RunEventChannel
from rag_app.web.api import create_app
from rag_app.web.streaming import (
    _run_and_store,
    encode_event,
    iter_ndjson,
    split_answer,
)
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
    PublicSource,
)

SNAPSHOT_ID = f"snap_{'a' * 32}"
DOCUMENT_ID = f"doc_{'b' * 32}"


class FakeReservation:
    """Simulate the stream lifecycle without a live provider."""

    def __init__(self, application, question: str, request_id: str) -> None:
        self.application = application
        self.question = question
        self.request_id = request_id
        self.closed = False

    def execute(self, *, on_trace=None, cancellation=None) -> DemoAnswer:
        if cancellation is not None:
            cancellation.raise_if_cancelled()
        if self.application.error is not None:
            raise self.application.error
        if on_trace is not None:
            on_trace(
                {
                    "event": "assistant_preface_ready",
                    "message": "関連する2つの資料を、同じ観点で比べてみます。",
                }
            )
            on_trace({"event": "planner_started"})
            on_trace({"event": "route_selected", "route": "retrieval"})
            on_trace(
                {
                    "event": "retrieval_finished",
                    "result_count": 1,
                    "sources": [{"document_id": DOCUMENT_ID, "page": 0}],
                }
            )
            on_trace({"event": "verifier_started"})
            on_trace({"event": "verifier_finished", "status": "accept"})
            on_trace({"event": "answer_finalized"})
        return self.application.answer_value(self.question, self.request_id)

    def close(self) -> None:
        self.closed = True


class FakeStreamApplication:
    """Expose only the interface required by the streaming adapter."""

    model_name = "test-model"
    index_fingerprint = "f" * 64

    def __init__(self, snapshot: DocumentWorkspaceSnapshot) -> None:
        self.snapshot = snapshot
        self.catalog = DocumentCatalog(snapshot)
        self.error: Exception | None = None
        self.busy = False
        self.last_reservation: FakeReservation | None = None

    def reserve_answer(self, question, *, request_id, history=()):
        del history
        if self.busy:
            raise ApplicationBusyError("private busy detail")
        self.last_reservation = FakeReservation(self, question, request_id)
        return self.last_reservation

    def answer_value(self, question: str, request_id: str) -> DemoAnswer:
        return DemoAnswer(
            request_id=request_id,
            standalone_question=question,
            snapshot_id=self.snapshot.snapshot_id,
            answer="結論です。根拠も確認しました。",
            route="retrieval",
            outcome="answered",
            verifier_status="accept",
            sources=(
                PublicSource(
                    document_id=DOCUMENT_ID,
                    title="公開ガイド",
                    publisher="デジタル庁",
                    source_url="https://www.digital.go.jp/example",
                    locator="page 1",
                ),
            ),
            events=(DemoEvent("answer", "completed", "検証済み回答を作成"),),
            elapsed_ms=10,
        )


class StreamingApiTest(unittest.TestCase):
    """Persist only on completion and withhold unverified text and internal details."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        root = Path(self.temporary_directory.name)
        source = root / "guide.pdf"
        source.write_bytes(b"document")
        record = DocumentRecord(
            document_id=DOCUMENT_ID,
            snapshot_id=SNAPSHOT_ID,
            local_path=source.resolve(),
            relative_path=Path("guide.pdf"),
            title="公開ガイド",
            collection="public",
            role="guideline",
            extension=".pdf",
            media_type="application/pdf",
            sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            capabilities=frozenset({DocumentCapability.SEMANTIC_SEARCH}),
            publisher="デジタル庁",
            source_url="https://www.digital.go.jp/example",
        )
        snapshot = DocumentWorkspaceSnapshot(
            snapshot_id=SNAPSHOT_ID,
            created_at="2026-10-04T00:00:00Z",
            documents=(record,),
            user_root_fingerprint="0" * 64,
        )
        self.application = FakeStreamApplication(snapshot)
        self.store = ConversationStore(root / "history.db", retention_days=0)
        self.store.initialize()
        self.api = create_app(
            self.application,
            conversation_store=self.store,
            frontend_dir=root / "missing",
            allowed_hosts=frozenset({"127.0.0.1", "localhost", "::1", "testserver"}),
            allowed_client_names=frozenset({"testclient"}),
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_streams_progress_verified_answer_and_completed_turn(self) -> None:
        with TestClient(self.api) as client:
            with client.stream(
                "POST",
                "/api/v1/conversations",
                headers={"accept": "application/x-ndjson"},
                json={"question": "概要は？"},
            ) as response:
                events = [json.loads(line) for line in response.iter_lines()]

            completed = events[-1]
            detail = client.get(
                f"/api/v1/conversations/{completed['turn']['conversation_id']}"
            )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            response.headers["content-type"].startswith("application/x-ndjson")
        )
        self.assertEqual(events[0]["type"], "run.accepted")
        self.assertEqual(events[1]["type"], "assistant.preface")
        self.assertEqual(events[-1]["type"], "turn.completed")
        self.assertEqual(
            [event["sequence"] for event in events],
            list(range(1, len(events) + 1)),
        )
        self.assertEqual(
            "".join(
                event["delta"] for event in events if event["type"] == "answer.delta"
            ),
            completed["turn"]["answer"],
        )
        verification_index = next(
            index
            for index, event in enumerate(events)
            if event.get("stage") == "verification"
            and event.get("status") == "completed"
        )
        first_delta_index = next(
            index
            for index, event in enumerate(events)
            if event["type"] == "answer.delta"
        )
        first_stage_index = next(
            index
            for index, event in enumerate(events)
            if event["type"] == "stage.updated"
        )
        self.assertLess(1, first_stage_index)
        self.assertLess(verification_index, first_delta_index)
        self.assertNotIn("概要は？", events[1]["message"])
        source = next(event for event in events if event["type"] == "source.discovered")
        self.assertEqual(source["source"]["title"], "公開ガイド")
        serialized_events = "\n".join(
            json.dumps(event, ensure_ascii=False) for event in events
        )
        self.assertNotIn(str(Path(self.temporary_directory.name)), serialized_events)
        self.assertEqual(detail.json()["turn_count"], 1)
        self.assertNotIn(events[1]["message"], completed["turn"]["answer"])
        self.assertTrue(self.application.last_reservation.closed)

    def test_english_fallback_matches_deltas_and_saved_turn(self) -> None:
        """Translate abstentions before splitting deltas and return identical text in restored history."""

        answer = replace(
            self.application.answer_value("Test", f"req_{'b' * 32}"),
            answer="根拠不足",
            outcome="fallback",
            verifier_status="reject",
            sources=(),
        )
        with (
            TestClient(self.api) as client,
            patch.object(self.application, "answer_value", return_value=answer),
        ):
            response = client.post(
                "/api/v1/conversations",
                headers={"accept": "application/x-ndjson"},
                json={"question": "Which policy applies?"},
            )
            events = [json.loads(line) for line in response.iter_lines()]
            completed = events[-1]
            text = "".join(
                event["delta"] for event in events if event["type"] == "answer.delta"
            )
            self.assertTrue(text.startswith("I could not find enough evidence"))
            self.assertEqual(completed["turn"]["answer"], text)
            self.assertEqual(
                client.get(completed["resource_url"]).json()["answer"], text
            )

    def test_returns_upfront_errors_and_safe_terminal_failure(self) -> None:
        with TestClient(self.api) as client:
            missing = client.post(
                f"/api/v1/conversations/conv_{'0' * 32}/turns",
                headers={"accept": "application/x-ndjson"},
                json={"question": "質問"},
            )
            self.application.busy = True
            busy = client.post(
                "/api/v1/conversations",
                headers={"accept": "application/x-ndjson"},
                json={"question": "質問"},
            )
            self.application.busy = False
            self.application.error = RuntimeError("/private/path secret")
            failed = client.post(
                "/api/v1/conversations",
                headers={"accept": "application/x-ndjson"},
                json={"question": "質問"},
            )
            invalid = client.post(
                "/api/v1/conversations",
                headers={"accept": "application/x-ndjson"},
                json={"question": ""},
            )
            client.app.state.application = None
            unavailable = client.post(
                "/api/v1/conversations",
                headers={"accept": "application/x-ndjson"},
                json={"question": "質問"},
            )

        self.assertEqual(missing.status_code, 404)
        self.assertEqual(busy.status_code, 409)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(unavailable.status_code, 503)
        terminal = json.loads(failed.text.splitlines()[-1])
        self.assertEqual(terminal["type"], "run.failed")
        self.assertIn("Could not generate an answer", terminal["message"])
        self.assertEqual(missing.json()["message"], "Conversation not found.")
        self.assertIn("Wait for the current question", busy.json()["message"])
        self.assertNotIn("/private", failed.text)
        self.assertNotIn("secret", failed.text)
        self.assertEqual(self.store.list_conversations(snapshot_id=SNAPSHOT_ID), ())

    def test_framing_and_disconnect_cancel_channel(self) -> None:
        encoded = encode_event({"value": "改行\nを含む"})
        self.assertEqual(encoded.count(b"\n"), 1)
        self.assertEqual(json.loads(encoded), {"value": "改行\nを含む"})

        channel = RunEventChannel()
        channel.publish({"type": "run.accepted"})
        body = iter_ndjson(channel)
        self.assertEqual(json.loads(next(body)), {"type": "run.accepted"})
        body.close()
        self.assertTrue(channel.token.cancelled)

    def test_answer_is_split_into_short_reconstructable_deltas(self) -> None:
        """Allow several render updates from a single HTTP chunk."""

        answer = "あ" * 80
        deltas = split_answer(answer)

        self.assertEqual("".join(deltas), answer)
        self.assertGreater(len(deltas), 2)
        self.assertTrue(all(len(delta) <= 24 for delta in deltas))

    def test_long_answer_remains_complete_after_progress_events_reach_cap(self) -> None:
        """Preserve the answer and terminal event after progress reaches its cap."""

        builder = PublicEventBuilder(
            "req_" + "3" * 32,
            max_progress_events=4,
        )
        self.assertIsNotNone(builder.accepted(None))
        for _ in range(8):
            builder.stage("planning", "started", "planning_started")

        answer = "長い回答です。" * 400
        deltas = split_answer(answer)
        events = [builder.answer_delta(delta) for delta in deltas]
        completed = builder.completed({"answer": answer}, "/api/v1/turns/turn_x")

        self.assertLessEqual(len(deltas), 16)
        self.assertEqual("".join(event.as_dict()["delta"] for event in events), answer)
        self.assertEqual(completed.type, "turn.completed")

    def test_cancelled_worker_does_not_save_a_partial_turn(self) -> None:
        reservation = FakeReservation(self.application, "質問", "req_" + "1" * 32)
        channel = RunEventChannel()
        channel.token.cancel()

        _run_and_store(
            reservation,
            self.store,
            None,
            self.application,
            channel,
            PublicEventBuilder(reservation.request_id),
        )

        self.assertEqual(self.store.list_conversations(snapshot_id=SNAPSHOT_ID), ())
        self.assertTrue(reservation.closed)


if __name__ == "__main__":
    unittest.main()
