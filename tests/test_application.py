"""Check that answers use a single snapshot and expose only public fields."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rag_app.answering import RoutingResult
from rag_app.application import (
    ApplicationBusyError,
    InvalidQuestionError,
    RagApplication,
)
from rag_app.contextualizer import ContextTurn, ContextualizationResult
from rag_app.document_catalog import DocumentCatalog
from rag_app.run_stream import RunDeadlineExceededError
from rag_app.trace import emit_trace
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)

SNAPSHOT_ID = f"snap_{'a' * 32}"
DOCUMENT_ID = f"doc_{'b' * 32}"


def _snapshot() -> DocumentWorkspaceSnapshot:
    record = DocumentRecord(
        document_id=DOCUMENT_ID,
        snapshot_id=SNAPSHOT_ID,
        local_path=Path("/private/never-expose/guide.pdf"),
        relative_path=Path("guide.pdf"),
        title="公開ガイド",
        collection="public-guide",
        role="guideline",
        extension=".pdf",
        media_type="application/pdf",
        sha256="c" * 64,
        capabilities=frozenset({DocumentCapability.SEMANTIC_SEARCH}),
        publisher="デジタル庁",
        source_url="https://www.digital.go.jp/assets/guide.pdf",
    )
    return DocumentWorkspaceSnapshot(
        snapshot_id=SNAPSHOT_ID,
        created_at="2026-10-04T00:00:00Z",
        documents=(record,),
        user_root_fingerprint="d" * 64,
    )


class RagApplicationTest(unittest.TestCase):
    """Verify exclusive execution, context resolution and public source projection."""

    def setUp(self) -> None:
        snapshot = _snapshot()
        self.application = RagApplication(
            snapshot=snapshot,
            catalog=DocumentCatalog(snapshot),
            vector_store=object(),
            model=object(),
            baseline_chain=object(),
            model_name="test-model",
            index_fingerprint="e" * 64,
        )

    def test_projects_trace_document_id_to_public_source(self) -> None:
        def fake_route(question: str, **_kwargs) -> RoutingResult:
            self.assertEqual(question, "質問")
            emit_trace("route_selected", route="retrieval")
            emit_trace(
                "retrieval_finished",
                result_count=1,
                sources=[
                    {"document_id": DOCUMENT_ID, "page": 1},
                    {"document_id": "doc_" + "0" * 32},
                ],
            )
            emit_trace("verifier_finished", status="accept")
            return RoutingResult("retrieval", "回答", "内部理由")

        with patch("rag_app.application.route_question", side_effect=fake_route):
            answer = self.application.answer(" 質問 ", request_id="req_test")

        self.assertEqual(answer.snapshot_id, SNAPSHOT_ID)
        self.assertEqual(answer.standalone_question, "質問")
        self.assertEqual(answer.sources[0].document_id, DOCUMENT_ID)
        self.assertEqual(answer.sources[0].title, "公開ガイド")
        self.assertEqual(answer.sources[0].locator, "page 2")
        self.assertNotIn("/private", repr(answer))
        self.assertNotIn("内部理由", repr(answer))

    def test_hides_observed_sources_not_adopted_by_final_answer(self) -> None:
        def fake_route(_question: str, **_kwargs) -> RoutingResult:
            emit_trace(
                "retrieval_finished",
                result_count=1,
                sources=[{"document_id": DOCUMENT_ID, "page": 1}],
            )
            emit_trace("verifier_finished", status="accept")
            return RoutingResult(
                "retrieval",
                "回答",
                "別の決定的根拠",
                source_ids=(),
            )

        with patch("rag_app.application.route_question", side_effect=fake_route):
            answer = self.application.answer("質問")

        self.assertEqual(answer.sources, ())

    def test_shows_only_locator_adopted_by_verified_claim(self) -> None:
        """Omit unused hits from the same document when listing final sources."""

        def fake_route(_question: str, **_kwargs) -> RoutingResult:
            emit_trace(
                "retrieval_finished",
                result_count=2,
                sources=[
                    {
                        "document_id": DOCUMENT_ID,
                        "page": 1,
                        "evidence_id": "ev_1111111111111111",
                    },
                    {
                        "document_id": DOCUMENT_ID,
                        "page": 8,
                        "evidence_id": "ev_2222222222222222",
                    },
                ],
            )
            emit_trace("verifier_finished", status="accept")
            return RoutingResult(
                "retrieval",
                "回答",
                "page 2の根拠",
                source_ids=(DOCUMENT_ID,),
                evidence_ids=("ev_1111111111111111",),
            )

        with patch("rag_app.application.route_question", side_effect=fake_route):
            answer = self.application.answer("質問")

        self.assertEqual([source.locator for source in answer.sources], ["page 2"])

    def test_preserves_answer_line_breaks_for_structured_display(self) -> None:
        """Preserve table and list line breaks through HTTP serialization."""

        formatted = "結論です。\n\n| 項目 | 内容 |\n| --- | --- |\n| A | B |"
        with patch(
            "rag_app.application.route_question",
            return_value=RoutingResult("retrieval", formatted, "根拠あり"),
        ):
            answer = self.application.answer("比較してください")

        self.assertEqual(answer.answer, formatted)

    def test_contextualizes_follow_up_and_can_request_clarification(self) -> None:
        history = (ContextTurn("前の質問", "前の回答"),)
        with (
            patch(
                "rag_app.application.contextualize_question",
                return_value=ContextualizationResult("公開ガイドの対象は？"),
            ),
            patch(
                "rag_app.application.route_question",
                return_value=RoutingResult("retrieval", "対象回答", "根拠あり"),
            ) as route,
        ):
            answer = self.application.answer("その対象は？", history=history)
        self.assertEqual(answer.standalone_question, "公開ガイドの対象は？")
        self.assertEqual(route.call_args.args[0], "公開ガイドの対象は？")

        with patch(
            "rag_app.application.contextualize_question",
            return_value=ContextualizationResult("", "どの資料ですか？"),
        ):
            clarification = self.application.answer("それは？", history=history)
        self.assertEqual(clarification.route, "contextualizer_clarification")
        self.assertEqual(clarification.answer, "どの資料ですか？")

    def test_conversation_answer_is_model_planned_instead_of_rule_matched(self) -> None:
        """Return the conversational planner's result independently of exact input phrasing."""

        conversation_model = object()
        self.application.conversation_model = conversation_model
        with (
            patch(
                "rag_app.application.plan_conversation",
                return_value=SimpleNamespace(
                    action="respond",
                    message="資料の検索や比較について、自然な言葉で案内します。",
                ),
            ) as planner,
            patch("rag_app.application.route_question") as route,
        ):
            answer = self.application.answer("どんな相談に乗れる？")

        self.assertEqual(answer.route, "assistant_conversation")
        self.assertEqual(
            answer.answer, "資料の検索や比較について、自然な言葉で案内します。"
        )
        planner.assert_called_once_with(
            "どんな相談に乗れる？",
            self.application.snapshot,
            conversation_model,
        )
        route.assert_not_called()

    def test_validation_and_lock_are_deterministic(self) -> None:

        for question in ("", "x" * 2_001):
            with (
                self.subTest(question_length=len(question)),
                self.assertRaises(InvalidQuestionError),
            ):
                self.application.answer(question)

        self.application._answer_lock.acquire()
        try:
            with self.assertRaises(ApplicationBusyError):
                self.application.answer("通常の質問")
        finally:
            self.application._answer_lock.release()

    def test_route_exception_releases_lock(self) -> None:
        with (
            patch(
                "rag_app.application.route_question",
                side_effect=RuntimeError("provider failure"),
            ),
            self.assertRaises(RuntimeError),
        ):
            self.application.answer("通常の質問")
        self.assertTrue(self.application._answer_lock.acquire(blocking=False))
        self.application._answer_lock.release()

    def test_enforces_deadline_after_conversation_model_call(self) -> None:
        self.application.max_run_seconds = 0.5
        with (
            patch("rag_app.run_stream.monotonic", side_effect=[0.0, 1.0]),
            patch(
                "rag_app.application.plan_conversation",
                return_value=SimpleNamespace(action="respond", message="案内"),
            ),
            self.assertRaises(RunDeadlineExceededError),
        ):
            self.application.answer("何ができますか")


if __name__ == "__main__":
    unittest.main()
