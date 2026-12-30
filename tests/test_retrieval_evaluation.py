"""Check retrieval evaluation schemas, metrics, preflight and storage."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from pydantic import ValidationError

from rag_app.retrieval_evaluation import (
    load_retrieval_suite,
    rank_metrics,
    summarize_retrieval_run,
    validate_retrieval_target,
    write_retrieval_run,
)
from rag_app.retrieval_evaluation_models import (
    ExpectedChunk,
    RetrievalCase,
    RetrievalCaseResult,
    RetrievalMetrics,
    RetrievalRun,
    RetrievalSuite,
)
from rag_app.settings import ROOT


class RetrievalEvaluationTest(unittest.TestCase):
    def test_tracked_suite_has_required_size_and_categories(self) -> None:
        suite, digest = load_retrieval_suite(
            ROOT / "evals" / "public-corpus" / "retrieval-cases.json"
        )

        self.assertGreaterEqual(len(suite.cases), 24)
        self.assertEqual(len(digest), 64)
        self.assertEqual(
            {case.category for case in suite.cases},
            {"exact_identifier", "paraphrase", "titleless", "multi_document"},
        )
        self.assertEqual(
            {case.split for case in suite.cases}, {"calibration", "evaluation"}
        )
        for split in ("calibration", "evaluation"):
            self.assertEqual(
                {case.category for case in suite.cases if case.split == split},
                {"exact_identifier", "paraphrase", "titleless", "multi_document"},
            )
        for case in suite.cases:
            self.assertEqual(
                {value.document_id for value in case.expected_chunks},
                set(case.expected_document_ids),
            )

    def test_rejects_suite_without_all_categories(self) -> None:
        suite, _digest = load_retrieval_suite(
            ROOT / "evals" / "public-corpus" / "retrieval-cases.json"
        )
        payload = suite.model_dump()
        payload["cases"] = [payload["cases"][0]] * 24

        with self.assertRaises(ValidationError):
            RetrievalSuite.model_validate(payload)

    def test_computes_recall_mrr_and_complete_coverage(self) -> None:
        metrics = rank_metrics(
            ["doc_a", "doc_b"],
            ["doc_x", "doc_a", "doc_y", "doc_b"],
        )

        self.assertEqual(metrics.recall_at_1, 0.0)
        self.assertEqual(metrics.recall_at_3, 0.5)
        self.assertEqual(metrics.recall_at_5, 1.0)
        self.assertEqual(metrics.reciprocal_rank, 0.5)
        self.assertTrue(metrics.complete_at_5)

    def test_evaluate_case_checks_terms_in_ranked_chunks(self) -> None:
        from langchain_core.documents import Document

        from rag_app.retrieval_evaluation import evaluate_case

        case = RetrievalCase(
            case_id="retrieval_exact_chunk",
            category="exact_identifier",
            query="DS-120のサービスデザイン",
            expected_document_ids=["doc_" + "a" * 64],
            expected_chunks=[
                ExpectedChunk(
                    document_id="doc_" + "a" * 64,
                    required_terms=["サービスデザイン"],
                )
            ],
        )
        relevant = Document(
            page_content="サービスデザインを実践する",
            metadata={"document_id": "doc_" + "a" * 64},
        )
        unrelated = Document(
            page_content="別の章",
            metadata={"document_id": "doc_" + "a" * 64},
        )
        retriever = SimpleNamespace(
            compare_rankings=lambda _query, k: SimpleNamespace(
                semantic=((unrelated, 0.1),),
                fused=(SimpleNamespace(document=relevant),),
            )
        )

        result = evaluate_case(case, retriever)

        self.assertEqual(result.semantic_chunk_coverage_at_10, 0.0)
        self.assertEqual(result.hybrid_chunk_coverage_at_10, 1.0)

    def test_preflight_rejects_missing_document_before_search(self) -> None:
        suite, _digest = load_retrieval_suite(
            ROOT / "evals" / "public-corpus" / "retrieval-cases.json"
        )
        manifest = SimpleNamespace(
            corpus_id=suite.corpus_id,
            corpus_version=suite.corpus_version,
        )
        snapshot = SimpleNamespace(documents=())

        with self.assertRaisesRegex(ValueError, "documents_missing"):
            validate_retrieval_target(suite, manifest, snapshot)

    def test_summary_detects_hybrid_regression_and_writes_atomic_json(self) -> None:
        perfect = self._metrics(1.0, 1.0)
        weak = self._metrics(0.0, 0.0)
        result = RetrievalCaseResult(
            case_id="retrieval_exact_test",
            category="exact_identifier",
            split="evaluation",
            expected_document_ids=["doc_a"],
            semantic_document_ids=["doc_a"],
            hybrid_document_ids=[],
            semantic_chunk_coverage_at_10=1.0,
            hybrid_chunk_coverage_at_10=0.0,
            semantic=perfect,
            hybrid=weak,
        )
        run = self._run([result])

        summary = summarize_retrieval_run(run)

        self.assertGreater(summary["quality_failure_count"], 0)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            write_retrieval_run(path, run)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["run_id"], run.run_id)
        self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_summary_excludes_calibration_cases_from_quality_gate(self) -> None:
        weak = self._metrics(0.0, 0.0)
        perfect = self._metrics(1.0, 1.0)
        calibration = RetrievalCaseResult(
            case_id="retrieval_exact_calibration",
            category="exact_identifier",
            split="calibration",
            expected_document_ids=["doc_a"],
            semantic_document_ids=[],
            hybrid_document_ids=[],
            semantic_chunk_coverage_at_10=0.0,
            hybrid_chunk_coverage_at_10=0.0,
            semantic=weak,
            hybrid=weak,
        )
        evaluation = RetrievalCaseResult(
            case_id="retrieval_exact_evaluation",
            category="exact_identifier",
            split="evaluation",
            expected_document_ids=["doc_a"],
            semantic_document_ids=["doc_a"],
            hybrid_document_ids=["doc_a"],
            semantic_chunk_coverage_at_10=1.0,
            hybrid_chunk_coverage_at_10=1.0,
            semantic=perfect,
            hybrid=perfect,
        )

        summary = summarize_retrieval_run(self._run([calibration, evaluation]))

        self.assertEqual(summary["case_count"], 1)
        self.assertEqual(summary["calibration_case_count"], 1)
        self.assertEqual(summary["quality_failure_count"], 0)

    @staticmethod
    def _metrics(recall: float, reciprocal_rank: float) -> RetrievalMetrics:
        complete = recall == 1.0
        return RetrievalMetrics(
            recall_at_1=recall,
            recall_at_3=recall,
            recall_at_5=recall,
            recall_at_10=recall,
            reciprocal_rank=reciprocal_rank,
            complete_at_1=complete,
            complete_at_3=complete,
            complete_at_5=complete,
            complete_at_10=complete,
        )

    @staticmethod
    def _run(results: list[RetrievalCaseResult]) -> RetrievalRun:
        return RetrievalRun(
            run_id="retrieval_test",
            git_revision="abc",
            corpus_id="corpus",
            corpus_version="version",
            suite_sha256="a" * 64,
            snapshot_id="snap_" + "b" * 64,
            index_fingerprint="c" * 64,
            embedding_model="embedding",
            retrieval_version="retrieval",
            started_at="2026-10-09T00:00:00+00:00",
            finished_at="2026-10-09T00:00:01+00:00",
            results=results,
        )


if __name__ == "__main__":
    unittest.main()
