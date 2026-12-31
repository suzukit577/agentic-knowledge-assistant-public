"""Save complete evaluation records and compare only matching document versions."""

import hashlib
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from rag_app.evaluation_models import (
    CaseResult,
    EvaluationCase,
    EvaluationRun,
    EvaluationSuite,
)
from rag_app.evaluation_report import (
    case_result,
    compare_runs,
    failure_result,
    summarize_run,
    write_run,
)
from rag_app.presentation import DemoAnswer
from rag_app.workspace_models import PublicSource
from scripts import evaluate_public_corpus as cli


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

    def test_cli_hashes_the_suite_and_reports_a_custom_output_after_failures(
        self,
    ) -> None:
        with (
            TemporaryDirectory() as directory,
            patch.object(cli, "build_rag_application") as build,
            patch.object(cli, "_git_revision", return_value="abc123"),
        ):
            application = build.return_value
            application.answer.side_effect = TimeoutError
            application.snapshot.snapshot_id = "snap_" + "c" * 32
            application.index_fingerprint = "d" * 64
            application.model_name = application.conversation_model_name = "mock"
            suite = Path(directory) / "cases.json"
            content = cli.DEFAULT_CASES.read_bytes() + b"\n"
            suite.write_bytes(content)
            output = Path(directory) / "custom.json"
            stdout = StringIO()
            with redirect_stdout(stdout):
                status = cli.main(["--cases", str(suite), "--output", str(output)])
            run = EvaluationRun.model_validate_json(output.read_bytes())
            summary = json.loads(stdout.getvalue())

        self.assertEqual(status, 1)
        self.assertEqual(run.suite_sha256, hashlib.sha256(content).hexdigest())
        self.assertEqual(summary["output"], "custom.json")
        self.assertEqual(summary["failure_count"], len(json.loads(content)["cases"]))
        self.assertEqual(summary["check_pass_rate"], 0.0)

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

        summary = summarize_run(suite, run, suite_sha256="f" * 64)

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

        summary = summarize_run(suite, failed, suite_sha256="f" * 64)

        self.assertEqual(summary["failure_count"], 0)
        self.assertEqual(summary["quality_failure_count"], 1)

    def test_failure_does_not_reduce_the_planned_number_of_checks(self) -> None:
        run = _run("snap_" + "c" * 32)
        other = _case().model_copy(update={"case_id": "case_second"})
        suite = EvaluationSuite.model_construct(
            schema_version=1,
            corpus_id=run.corpus_id,
            corpus_version=run.corpus_version,
            cases=[_case(), other],
        )
        failed = failure_result(other.case_id, TimeoutError(), 10)
        mixed = run.model_copy(update={"results": [*run.results, failed]})
        summary = summarize_run(suite, mixed, suite_sha256="f" * 64)
        self.assertEqual(summary["failure_count"], 1)
        self.assertEqual(summary["quality_failure_count"], 1)
        self.assertEqual(summary["check_pass_rate"], 0.5)

    def test_equal_score_with_a_different_outcome_is_not_a_regression(self) -> None:
        run = _run("snap_" + "c" * 32)
        failure = failure_result(_case().case_id, TimeoutError(), 10)
        withheld = CaseResult(
            case_id=failure.case_id,
            status="fallback",
            behavior_matches=False,
            criteria_results=[False, False],
            elapsed_ms=1,
        )
        endpoints = [
            run.model_copy(update={"results": [item]}) for item in (failure, withheld)
        ]
        for a, b in (endpoints, endpoints[::-1]):
            self.assertEqual(compare_runs(a, b)[failure.case_id], "changed")
        self.assertEqual(compare_runs(endpoints[0], run)[failure.case_id], "improved")
        self.assertEqual(compare_runs(run, endpoints[0])[failure.case_id], "regressed")

    def test_summary_rejects_mismatched_behavior_or_missing_criteria(self) -> None:
        run = _run("snap_" + "c" * 32)
        for change in ({"expected_behavior": "fallback"}, {"criteria": ["has_source"]}):
            suite = EvaluationSuite.model_construct(
                schema_version=1,
                corpus_id=run.corpus_id,
                corpus_version=run.corpus_version,
                cases=[_case().model_copy(update=change)],
            )
            with self.assertRaises(ValueError):
                summarize_run(suite, run, suite_sha256="f" * 64)

    def test_summary_checks_identity_even_when_case_ids_are_unchanged(self) -> None:
        run = _run("snap_" + "c" * 32)
        suite = EvaluationSuite.model_construct(
            schema_version=1,
            corpus_id=run.corpus_id,
            corpus_version=run.corpus_version,
            cases=[_case()],
        )
        with self.assertRaisesRegex(ValueError, "suite"):
            summarize_run(suite, run, suite_sha256="b" * 64)
        for field in ("corpus_id", "corpus_version"):
            with self.assertRaisesRegex(ValueError, "suite"):
                summarize_run(
                    suite.model_copy(update={field: "different"}),
                    run,
                    suite_sha256="f" * 64,
                )
        failure = failure_result(_case().case_id, TimeoutError(), 10)
        invalid = failure.model_copy(update={"criteria_results": [True, True]})
        with self.assertRaisesRegex(ValueError, "Failed cases"):
            summarize_run(
                suite,
                run.model_copy(update={"results": [invalid]}),
                suite_sha256="f" * 64,
            )

    def test_compare_rejects_different_questions_at_the_same_snapshot(self) -> None:
        run = _run("snap_" + "c" * 32)
        changed = run.model_copy(update={"suite_sha256": "a" * 64})
        with self.assertRaisesRegex(ValueError, "suite"):
            compare_runs(run, changed)

    def test_duplicate_results_never_inflate_coverage(self) -> None:
        run = _run("snap_" + "c" * 32)
        repeated = run.model_copy(update={"results": run.results * 2})
        suite = EvaluationSuite.model_construct(cases=[_case()])
        for left, right in ((run, repeated), (repeated, run)):
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                compare_runs(left, right)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            summarize_run(suite, repeated, suite_sha256="f" * 64)

    def test_case_missing_from_either_run_stays_visible(self) -> None:
        run = _run("snap_" + "c" * 32)
        empty = run.model_copy(update={"results": []})
        for left, right in ((run, empty), (empty, run)):
            self.assertEqual(
                compare_runs(left, right), {"case_public_source": "unavailable"}
            )


if __name__ == "__main__":
    unittest.main()
