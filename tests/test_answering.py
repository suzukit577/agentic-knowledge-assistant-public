"""Verify follow-up research and stopping conditions after a failed review."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from langchain_core.documents import Document

from rag_app.agents.runtime import AgentAnswer
from rag_app.answering import answer_with_baseline_rag, finish_candidate
from rag_app.run_stream import RunDeadlineExceededError, cancellation_scope
from rag_app.settings import UNKNOWN_ANSWER


class AnsweringTest(unittest.TestCase):
    def test_baseline_keeps_locator_specific_evidence(self) -> None:
        documents = [
            Document(
                page_content="旧情報",
                metadata={"document_id": "doc_guide", "title": "ガイド", "page": 0},
            ),
            Document(
                page_content="採用情報",
                metadata={"document_id": "doc_guide", "title": "ガイド", "page": 7},
            ),
        ]
        vector_store = SimpleNamespace(
            similarity_search=lambda _query, k: documents[:k]
        )
        chain = SimpleNamespace(
            invoke=lambda _payload: SimpleNamespace(
                content='{"answer":"採用情報","reason":"page 8"}'
            )
        )
        verified_candidates: list[AgentAnswer] = []

        def accept(_question, candidate, _model, **_kwargs):
            verified_candidates.append(candidate)
            return candidate

        with patch("rag_app.answering.verify_answer", side_effect=accept):
            answer_with_baseline_rag(
                "採用情報は？",
                "採用情報",
                vector_store,
                chain,
                object(),
            )

        evidence = verified_candidates[0].evidence
        self.assertEqual(
            [item["source"]["locator"] for item in evidence], ["page 1", "page 8"]
        )
        self.assertEqual(
            [item["observation"]["content"] for item in evidence],
            ["旧情報", "採用情報"],
        )

    def test_researches_once_after_verifier_reject(self) -> None:
        first = AgentAnswer("候補", "最初", ({"ok": True},))
        second = AgentAnswer("確定", "追加根拠", ({"ok": True},))
        retry_queries: list[str] = []

        with patch(
            "rag_app.answering.verify_answer",
            side_effect=[None, second],
        ) as verifier:
            result = finish_candidate(
                "retrieval",
                "質問",
                first,
                object(),
                "根拠不足",
                retry_candidate=lambda query: retry_queries.append(query) or second,
            )

        self.assertEqual(result.answer, "確定")
        self.assertEqual(verifier.call_count, 2)
        self.assertEqual(len(retry_queries), 1)

    def test_composite_retry_compares_remaining_time_with_measured_duration(self):
        candidate = AgentAnswer("候補", "根拠", ({"ok": True},))
        for now, accepted, expected_retry in [
            (16, False, True),
            (17, False, False),
            (17, True, False),
        ]:
            retry = Mock(return_value=candidate)
            with (
                self.subTest(now=now, accepted=accepted),
                patch("rag_app.run_stream.monotonic", return_value=10) as clock,
                cancellation_scope(None, timeout_seconds=10),
                patch(
                    "rag_app.answering.verify_answer",
                    side_effect=[candidate if accepted else None, candidate],
                ),
            ):
                clock.return_value = now
                result = finish_candidate(
                    "composite",
                    "質問",
                    candidate,
                    object(),
                    "根拠不足",
                    retry,
                    investigation_started_at=12,
                )
                self.assertEqual(retry.call_count, int(expected_retry))
                self.assertEqual(
                    result.answer,
                    "候補" if accepted or expected_retry else UNKNOWN_ANSWER,
                )

    def test_expired_composite_investigation_does_not_count_as_fallback(self):
        candidate = AgentAnswer("候補", "根拠", ({"ok": True},))
        retry = Mock()
        with (
            patch("rag_app.run_stream.monotonic", return_value=10) as clock,
            cancellation_scope(None, timeout_seconds=10),
            patch("rag_app.answering.verify_answer", return_value=None),
            self.assertRaises(RunDeadlineExceededError),
        ):
            clock.return_value = 20
            finish_candidate(
                "composite",
                "質問",
                candidate,
                object(),
                "根拠不足",
                retry,
                investigation_started_at=12,
            )
        retry.assert_not_called()

    def test_passes_safe_rejection_reason_to_retry(self) -> None:
        candidate = AgentAnswer("候補", "根拠", ({"ok": True},))
        retry_queries: list[str] = []

        def reject_then_accept(question, answer, model, **kwargs):
            del question, answer, model
            if callback := kwargs.get("on_reject"):
                callback("invalid_claim_citations")
                return None
            return candidate

        with patch(
            "rag_app.answering.verify_answer",
            side_effect=reject_then_accept,
        ):
            finish_candidate(
                "retrieval",
                "質問",
                candidate,
                object(),
                "根拠不足",
                retry_candidate=lambda query: retry_queries.append(query) or candidate,
            )

        self.assertIn("invalid_claim_citations", retry_queries[0])

    def test_falls_back_after_only_one_retry(self) -> None:
        candidate = AgentAnswer("候補", "根拠", ({"ok": True},))
        retries = 0

        def retry(_query: str) -> AgentAnswer:
            nonlocal retries
            retries += 1
            return candidate

        with patch("rag_app.answering.verify_answer", return_value=None):
            result = finish_candidate(
                "retrieval",
                "質問",
                candidate,
                object(),
                "根拠不足",
                retry_candidate=retry,
            )

        self.assertEqual(result.answer, UNKNOWN_ANSWER)
        self.assertEqual(retries, 1)


if __name__ == "__main__":
    unittest.main()
