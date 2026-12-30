"""Check public question coverage and independence from production processing."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from rag_app.corpus_manifest import load_manifest
from rag_app.document_loading import load_and_split_snapshot
from rag_app.evaluation_models import EvaluationSuite
from rag_app.presentation import DemoAnswer
from rag_app.retrieval_evaluation import _chunk_coverage, load_retrieval_suite
from rag_app.settings import (
    DEMO_CURRENT_DIR,
    DEMO_MANIFEST_PATH,
    ROOT,
)
from rag_app.workspace_discovery import discover_workspace
from scripts import evaluate_public_corpus


class PublicEvaluationTest(unittest.TestCase):
    """Check case schemas, document IDs and independence from the production path."""

    def test_suite_has_required_size_categories_and_manifest(self) -> None:
        suite = EvaluationSuite.model_validate_json(
            (ROOT / "evals" / "public-corpus" / "cases.json").read_text(
                encoding="utf-8"
            )
        )
        manifest = load_manifest(DEMO_MANIFEST_PATH)
        self.assertEqual(suite.corpus_id, manifest.corpus_id)
        self.assertEqual(suite.corpus_version, manifest.corpus_version)
        self.assertGreaterEqual(len(suite.cases), 12)
        self.assertEqual(len({case.category for case in suite.cases}), 5)
        content_only = [
            case for case in suite.cases if case.case_id.startswith("case_discovery_")
        ]
        self.assertGreaterEqual(len(content_only), 3)
        for case in content_only:
            self.assertNotIn("DS-", case.question)
            self.assertNotIn(".pdf", case.question)
            self.assertNotIn(".xlsx", case.question)

    def test_installed_public_corpus_contains_required_documents_and_retrieval_terms(
        self,
    ) -> None:
        if not DEMO_CURRENT_DIR.exists():
            self.skipTest(
                "Download the public demo corpus with scripts/fetch_demo_corpus.py and rerun the test."
            )
        suite = EvaluationSuite.model_validate_json(
            (ROOT / "evals" / "public-corpus" / "cases.json").read_text(
                encoding="utf-8"
            )
        )
        # Require all expected IDs to resolve from public sources alone.
        with TemporaryDirectory() as user_directory:
            snapshot = discover_workspace(
                load_manifest(DEMO_MANIFEST_PATH),
                DEMO_CURRENT_DIR,
                Path(user_directory),
            )
        document_ids = {document.document_id for document in snapshot.documents}
        for case in suite.cases:
            with self.subTest(case_id=case.case_id):
                self.assertTrue(set(case.required_document_ids) <= document_ids)

        retrieval, _ = load_retrieval_suite(
            ROOT / "evals" / "public-corpus" / "retrieval-cases.json"
        )
        chunks = load_and_split_snapshot(snapshot)
        for query in retrieval.cases:
            with self.subTest(case_id=query.case_id):
                # A ranking change cannot satisfy a criterion that fails even across all chunks.
                self.assertEqual(_chunk_coverage(query, chunks), 1.0)

    def test_production_modules_do_not_import_evaluation_cases(self) -> None:
        offenders = []
        for path in (ROOT / "rag_app").rglob("*.py"):
            if path.name.startswith("evaluation_"):
                continue
            text = path.read_text(encoding="utf-8")
            if "evals/public-corpus" in text or "cases.json" in text:
                offenders.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(offenders, [])

    def test_rejects_incomplete_category_coverage(self) -> None:
        case = {
            "case_id": "case_only_one",
            "category": "single_document",
            "question": "質問",
            "expected_behavior": "answer",
            "required_document_ids": [],
            "criteria": ["has_source"],
        }
        with self.assertRaises(ValueError):
            EvaluationSuite.model_validate(
                {
                    "schema_version": 1,
                    "corpus_id": "demo",
                    "corpus_version": "v1",
                    "cases": [
                        {**case, "case_id": f"case_only_{index:02d}"}
                        for index in range(12)
                    ],
                }
            )

    def test_cli_rejects_mismatched_corpus_before_application_startup(self) -> None:
        with TemporaryDirectory(dir=ROOT) as directory:
            suite_path = Path(directory) / "cases.json"
            suite_path.write_text(
                json.dumps(_suite_payload(corpus_id="other-corpus")),
                encoding="utf-8",
            )
            output = Path(directory) / "run.json"
            with (
                mock.patch.object(
                    evaluate_public_corpus,
                    "load_registered_manifest",
                    return_value=SimpleNamespace(
                        corpus_id="active-corpus", corpus_version="v1"
                    ),
                ),
                mock.patch.object(
                    evaluate_public_corpus, "build_rag_application"
                ) as create_application,
            ):
                status = evaluate_public_corpus.main(
                    ["--cases", str(suite_path), "--output", str(output)]
                )

        self.assertEqual(status, 2)
        create_application.assert_not_called()
        self.assertFalse(output.exists())

    def test_cli_saves_run_but_fails_when_quality_expectation_is_unmet(self) -> None:
        payload = _suite_payload(corpus_id="active-corpus")
        payload["cases"][0]["expected_behavior"] = "answer"
        payload["cases"][0]["criteria"] = ["has_source"]
        fallback = DemoAnswer(
            request_id="req_" + "a" * 32,
            standalone_question="質問",
            snapshot_id="snap_" + "b" * 64,
            answer="資料からは十分な根拠を確認できませんでした。",
            route="retrieval",
            outcome="fallback",
            verifier_status="reject",
            sources=(),
            events=(),
            elapsed_ms=1,
        )
        application = SimpleNamespace(
            snapshot=SimpleNamespace(snapshot_id=fallback.snapshot_id),
            index_fingerprint="c" * 64,
            model_name="test-model",
            answer=mock.Mock(return_value=fallback),
        )
        with TemporaryDirectory(dir=ROOT) as directory:
            suite_path = Path(directory) / "cases.json"
            suite_path.write_text(json.dumps(payload), encoding="utf-8")
            output = Path(directory) / "run.json"
            with (
                mock.patch.object(
                    evaluate_public_corpus,
                    "load_registered_manifest",
                    return_value=SimpleNamespace(
                        corpus_id="active-corpus", corpus_version="v1"
                    ),
                ),
                mock.patch.object(
                    evaluate_public_corpus,
                    "build_rag_application",
                    return_value=application,
                ),
            ):
                status = evaluate_public_corpus.main(
                    ["--cases", str(suite_path), "--output", str(output)]
                )
            run = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(status, 1)
        self.assertEqual(run["corpus_id"], "active-corpus")
        self.assertEqual(run["corpus_version"], "v1")


def _suite_payload(*, corpus_id: str) -> dict:
    categories = (
        "single_document",
        "multi_document",
        "table_or_number",
        "unanswerable",
        "format_specific",
    )
    return {
        "schema_version": 1,
        "corpus_id": corpus_id,
        "corpus_version": "v1",
        "cases": [
            {
                "case_id": f"case_preflight_{index:02d}",
                "category": categories[index % len(categories)],
                "question": f"質問{index}",
                "expected_behavior": "fallback",
                "required_document_ids": [],
                "criteria": ["fallback"],
            }
            for index in range(12)
        ],
    }


if __name__ == "__main__":
    unittest.main()
