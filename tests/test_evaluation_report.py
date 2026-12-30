"""Save complete evaluation records and compare only matching document versions."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.evaluation_models import (
    CaseResult,
    EvaluationCase,
    EvaluationRun,
    EvaluationSuite,
)
from rag_app.evaluation_report import (
    case_result,
    compare_runs,
    summarize_run,
    write_run,
)
from rag_app.presentation import DemoAnswer
from rag_app.workspace_models import PublicSource


def _case() -> EvaluationCase:
    return EvaluationCase(
        case_id="case_public_source",
        category="single_document",
        question="公開資料を確認してください。",
        expected_behavior="answer",
        required_document_ids=[f"doc_{'a' * 32}"],
        criteria=[f"source:doc_{'a' * 32}", "answer_contains:回答"],
    )


def _answer(text: str = "回答です") -> DemoAnswer:
    return DemoAnswer(
        request_id=f"req_{'b' * 32}",
        standalone_question="公開資料を確認してください。",
        snapshot_id=f"snap_{'c' * 32}",
        answer=text,
        route="retrieval",
        outcome="answered",
        verifier_status="accept",
        sources=(
            PublicSource(
                document_id=f"doc_{'a' * 32}",
                title="公開ガイド",
                publisher="デジタル庁",
                source_url="https://www.digital.go.jp/assets/guide.pdf",
                locator="page 1",
            ),
        ),
        events=(),
        elapsed_ms=10,
    )


def _run(snapshot_id: str, answer: str = "回答です") -> EvaluationRun:
    return EvaluationRun(
        run_id="run_test",
        git_revision="abc123",
        corpus_id="public-corpus",
        corpus_version="2026-01-01",
        snapshot_id=snapshot_id,
        index_fingerprint="d" * 64,
        model="test-model",
        conversation_model="test-conversation-model",
        temperature=0,
        prompt_sha256="e" * 64,
        suite_sha256="f" * 64,
        started_at="2026-10-04T00:00:00Z",
        finished_at="2026-10-04T00:00:01Z",
        results=[case_result(_case(), _answer(answer))],
    )


class EvaluationReportTest(unittest.TestCase):
    """Keep only run conditions and public sources in the result metadata."""

    def test_serializes_all_reproduction_fields_without_path(self) -> None:
        run = _run(f"snap_{'c' * 32}")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            write_run(path, run)
            payload = json.loads(path.read_text(encoding="utf-8"))

        for field in (
            "git_revision",
            "corpus_id",
            "corpus_version",
            "snapshot_id",
            "index_fingerprint",
            "model",
            "conversation_model",
            "temperature",
            "prompt_sha256",
            "suite_sha256",
            "started_at",
            "finished_at",
            "results",
        ):
            self.assertIn(field, payload)
        self.assertEqual(payload["results"][0]["criteria_results"], [True, True])
        self.assertTrue(payload["results"][0]["behavior_matches"])
        self.assertTrue(all(payload["results"][0]["style_results"].values()))
        self.assertNotIn("local_path", json.dumps(payload))

    def test_compares_only_same_snapshot(self) -> None:
        snapshot = f"snap_{'c' * 32}"
        self.assertEqual(
            compare_runs(_run(snapshot), _run(snapshot)),
            {"case_public_source": "unchanged"},
        )
        with self.assertRaisesRegex(ValueError, "異なるsnapshot"):
            compare_runs(_run(snapshot), _run(f"snap_{'e' * 32}"))

    def test_summarizes_answerable_and_fallback_cases_separately(self) -> None:
        # Test the minimum suite size of 12 cases separately from aggregation.
        suite = EvaluationSuite.model_construct(
            schema_version=1,
            corpus_id="public-corpus",
            corpus_version="2026-01-01",
            cases=[
                EvaluationCase(
                    case_id="case_answerable",
                    category="single_document",
                    question="公開資料の目的は？",
                    expected_behavior="answer",
                    required_document_ids=[],
                    criteria=["has_source"],
                ),
                EvaluationCase(
                    case_id="case_unanswerable",
                    category="unanswerable",
                    question="資料外の情報は？",
                    expected_behavior="fallback",
                    required_document_ids=[],
                    criteria=["fallback"],
                ),
            ],
        )
        run = EvaluationRun(
            run_id="run_summary",
            git_revision="abc123",
            corpus_id="public-corpus",
            corpus_version="2026-01-01",
            snapshot_id=f"snap_{'d' * 32}",
            index_fingerprint="d" * 64,
            model="test-model",
            conversation_model="test-conversation-model",
            temperature=0,
            prompt_sha256="e" * 64,
            suite_sha256="f" * 64,
            started_at="2026-10-04T00:00:00Z",
            finished_at="2026-10-04T00:00:01Z",
            results=[
                CaseResult(
                    case_id="case_answerable",
                    status="answer",
                    behavior_matches=True,
                    criteria_results=[True],
                    elapsed_ms=1,
                ),
                CaseResult(
                    case_id="case_unanswerable",
                    status="fallback",
                    behavior_matches=True,
                    criteria_results=[True],
                    elapsed_ms=1,
                ),
            ],
        )

        summary = summarize_run(suite, run)

        self.assertEqual(summary["answerable_pass_count"], 1)
        self.assertEqual(summary["fallback_pass_count"], 1)
        self.assertEqual(summary["unexpected_answer_count"], 0)
        self.assertEqual(summary["check_pass_rate"], 1.0)
        self.assertEqual(summary["quality_failure_count"], 0)

    def test_counts_expected_behavior_or_criterion_failure_as_quality_failure(
        self,
    ) -> None:
        suite = EvaluationSuite.model_construct(
            schema_version=1,
            corpus_id="public-corpus",
            corpus_version="2026-01-01",
            cases=[_case()],
        )
        failed = _run(f"snap_{'c' * 32}", answer="不一致です")

        summary = summarize_run(suite, failed)

        self.assertEqual(summary["failure_count"], 0)
        self.assertEqual(summary["quality_failure_count"], 1)


if __name__ == "__main__":
    unittest.main()
