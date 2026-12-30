"""Check public questions, transfer limits, scoring and aggregation offline."""

import unittest
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from langchain_core.documents import Document
from openai import RateLimitError

from rag_app.application_factory import build_rag_application
from rag_app.corpus_registry import load_registered_manifest, resolve_corpus
from rag_app.evaluation_models import EvaluationSource, EvaluationSuite
from rag_app.evaluation_report import failure_result, validate_suite_target
from scripts.benchmark_public import (
    BASE,
    ROOT,
    EmbeddingUsage,
    check_public_index,
    estimate_usd,
    measure,
    planned_trials,
)
from scripts.review_public_answers import (
    Verdict,
    cited_text,
    excerpts,
    grade_if_available,
    packets,
    score,
    summarize,
)


def suite_from(filename):
    return EvaluationSuite.model_validate_json((BASE / filename).read_bytes())


class PublicBenchmarkTest(unittest.TestCase):
    def test_new_questions_are_distinct_and_match_registered_versions(self):
        questions = {case.question for case in suite_from("cases.json").cases}
        for name, size, negatives in [
            ("guidelines", 30, 3),
            ("gif", 20, 2),
            ("english", 12, 2),
        ]:
            suite = suite_from(f"{name}-holdout.json")
            registration = resolve_corpus(
                suite.corpus_id,
                project_root=ROOT,
                documents_root=ROOT / "data/documents",
            )
            validate_suite_target(suite, load_registered_manifest(registration))
            self.assertEqual(len(suite.cases), size)
            self.assertEqual(
                sum(c.expected_behavior == "fallback" for c in suite.cases), negatives
            )
            self.assertEqual(len(planned_trials(suite)), size + 4)
            for case in suite.cases:
                self.assertNotIn(case.question, questions)
                questions.add(case.question)
                if case.expected_behavior == "fallback":
                    self.assertEqual(case.criteria, ["fallback"])
                    self.assertFalse(case.required_document_ids)
                else:
                    self.assertTrue(case.required_document_ids)
                    self.assertEqual(
                        {
                            s.removeprefix("source:")
                            for s in case.criteria
                            if s.startswith("source:")
                        },
                        set(case.required_document_ids),
                    )

    def test_mixed_workspace_is_rejected_before_preparing_index(self):
        suite = suite_from("guidelines-holdout.json")
        doc = SimpleNamespace(document_id="doc_test", collection="user")
        with (
            patch(
                "scripts.benchmark_public.load_registered_manifest", return_value=suite
            ),
            patch(
                "scripts.benchmark_public.discover_workspace",
                return_value=SimpleNamespace(documents=[doc]),
            ),
            self.assertRaisesRegex(ValueError, "public_documents_only"),
        ):
            check_public_index(suite, require_ready=False)

    def test_changed_snapshot_stops_before_embedding(self):
        with (
            patch("rag_app.application_factory.os.getenv", return_value="test"),
            patch("rag_app.application_factory.load_registered_manifest"),
            patch(
                "rag_app.application_factory.discover_workspace",
                return_value=SimpleNamespace(snapshot_id="changed"),
            ),
            patch("rag_app.application_factory.get_vector_store") as build,
            self.assertRaisesRegex(ValueError, "benchmark_snapshot_changed"),
        ):
            build_rag_application(expected_snapshot_id="approved")
        build.assert_not_called()

    def test_usage_meter_preserves_embedding_response(self):
        client = Mock()
        client.create.return_value.usage.prompt_tokens = 31
        meter = EmbeddingUsage(client)
        self.assertIs(meter.create(input="質問"), client.create.return_value)
        client.create.assert_called_once_with(input="質問")
        self.assertEqual(meter.tokens, 31)

    def test_aggregate_cost_distinguishes_cached_input_and_unknown_models(self):
        counts = dict(
            input_tokens=300000,
            input_token_details={"cache_read": 100000},
            output_tokens=1000,
        )
        self.assertAlmostEqual(
            estimate_usd({"gpt-5.5-2026-04-23": counts}, 1000), 1.08013
        )
        self.assertIsNone(estimate_usd({"other": counts}, 0))
        self.assertIsNone(estimate_usd({}, 0))
        self.assertIsNone(estimate_usd({"gpt-5.5": dict(counts, input_tokens=0)}, 0))

    def test_citation_cannot_borrow_a_nearby_page_or_a_different_file(self):
        doc = Document(
            page_content="対象",
            metadata=dict(
                extension=".pdf",
                page=1,
                document_id="doc_a",
                title="資料",
                source_url="https://example.org",
            ),
        )
        self.assertEqual(cited_text(doc, "page 2"), "対象")
        self.assertFalse(cited_text(doc, "page 1"))
        self.assertFalse(cited_text(doc, None))
        ref = EvaluationSource(
            document_id="doc_a",
            title="資料",
            source_url="https://example.org",
            locator="page 2",
        )
        for change in (
            {"title": "別の資料"},
            {"source_url": None},
            {"document_id": "doc_b"},
        ):
            evidence = excerpts("質問", "回答", [doc], [ref.model_copy(update=change)])
            self.assertFalse(evidence[0]["passages"])

    def test_markdown_range_and_sheet_must_match(self):
        doc = Document(page_content="前\n本文\n後", metadata={"extension": ".md"})
        self.assertEqual(cited_text(doc, "lines 2-2"), "本文")
        self.assertFalse(cited_text(doc, "lines 0-2"))
        self.assertFalse(cited_text(doc, "lines 1-4"))
        doc.metadata = {"extension": ".xlsx", "sheet_name": "表1"}
        self.assertEqual(cited_text(doc, "表1"), doc.page_content)
        self.assertFalse(cited_text(doc, "表10"))

    def test_model_cannot_confirm_an_answer_without_evidence(self):
        model = Mock()
        model.invoke.return_value = {
            "parsed": Verdict(label="supported", reason="一致"),
            "raw": SimpleNamespace(usage_metadata=None),
        }
        report = score(model, (("case_test", 1), "answer", {"evidence": []}))
        self.assertEqual(report["label"], "unverified")
        self.assertIsNone(report["estimated_usd"])

    def test_failure_and_abstention_do_not_call_judge(self):
        model = Mock()
        for status, label in [
            ("failure", "failure"),
            ("fallback", "abstained"),
            ("clarify", "clarify"),
        ]:
            self.assertEqual(
                score(model, (("case_test", 1), status, {}))["label"], label
            )
        model.invoke.assert_not_called()

    def test_credit_exhaustion_stops_search_and_queued_grading(self):
        error = RuntimeError("internal provider detail")
        error.code = "insufficient_quota"
        app = Mock()
        app.answer.side_effect = error
        stop = Event()
        case = suite_from("english-holdout.json").cases[0]
        row = measure(app, SimpleNamespace(tokens=0), case, 1, stop)
        self.assertTrue(stop.is_set())
        self.assertEqual(row["retrieval_error"], "skipped_insufficient_quota")
        self.assertEqual(row["result"]["status"], "failure")
        self.assertNotIn("internal provider detail", repr(row))
        app.vector_store.similarity_search.assert_not_called()

        model = Mock()
        model.invoke.side_effect = error
        stop = Event()
        entry = ((case.case_id, 1), "answer", {"evidence": []})
        self.assertIsNone(grade_if_available(model, entry, stop))
        self.assertTrue(stop.is_set())
        self.assertIsNone(grade_if_available(model, entry, stop))
        model.invoke.assert_called_once()

    def test_credit_balance_exhaustion_from_the_sdk_stops_the_queue(self):
        response = httpx.Response(
            429, request=httpx.Request("POST", "https://example.invalid")
        )
        case = suite_from("english-holdout.json").cases[0]
        for body in (
            {"type": "insufficient_quota", "code": "credit_balance_exhausted"},
            {"type": "insufficient_quota"},
            {"code": "credit_balance_exhausted"},
        ):
            with self.subTest(body=body):
                error = RateLimitError("provider detail", response=response, body=body)
                stop = Event()
                app = Mock()
                app.answer.side_effect = error
                row = measure(app, SimpleNamespace(tokens=0), case, 1, stop)
                self.assertTrue(stop.is_set())
                self.assertNotIn("provider detail", repr(row))
                app.vector_store.similarity_search.assert_not_called()
                stop = Event()
                model = Mock()
                model.invoke.side_effect = error
                entry = ((case.case_id, 1), "answer", {"evidence": []})
                self.assertIsNone(grade_if_available(model, entry, stop))
                self.assertTrue(stop.is_set())
                self.assertIsNone(grade_if_available(model, entry, stop))
                model.invoke.assert_called_once()

    def test_temporary_rate_limit_does_not_signal_credit_exhaustion(self):
        response = httpx.Response(
            429, request=httpx.Request("POST", "https://example.invalid")
        )
        model = Mock()
        model.invoke.side_effect = RateLimitError(
            "provider detail",
            response=response,
            body={"type": "tokens", "code": "rate_limit_exceeded"},
        )
        stop = Event()
        with self.assertRaises(RateLimitError):
            grade_if_available(model, (("case", 1), "answer", {"evidence": []}), stop)
        self.assertFalse(stop.is_set())

    def test_other_errors_do_not_imply_an_empty_balance(self):
        app = Mock()
        app.answer.side_effect = TimeoutError()
        app.vector_store.similarity_search.return_value = []
        stop = Event()
        case = suite_from("english-holdout.json").cases[0]
        row = measure(app, SimpleNamespace(tokens=0), case, 1, stop)
        self.assertFalse(stop.is_set())
        self.assertEqual(row["result"]["failure_type"], "TimeoutError")
        app.vector_store.similarity_search.assert_called_once()
        model = Mock()
        model.invoke.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            grade_if_available(model, ((case.case_id, 1), "answer", {}), stop)
        self.assertFalse(stop.is_set())

    def test_trial_identity_keeps_failures_out_of_answers_and_abstentions(self):
        suite = suite_from("gif-holdout.json")
        rows = [
            dict(
                trial=n,
                result=failure_result(c.case_id, TimeoutError(), 100).model_dump(),
                usage={},
                answer_embedding_tokens=0,
                ranking=None,
                retrieval_error=None,
            )
            for c, n in planned_trials(suite)
        ]
        first = [r for r in rows if r["trial"] == 1]
        first[-1]["result"]["elapsed_ms"] = 1000
        first[-2]["result"]["elapsed_ms"] = 900
        grades = [score(None, p) for p in packets(suite, [], rows)]
        result = summarize(suite, rows, list(reversed(grades)))
        self.assertEqual(result["first"]["p95_ms"], 900)
        self.assertEqual(result["extra"]["p95_ms"], 100)
        for group, count in [("first", 20), ("extra", 4)]:
            self.assertEqual(result[group]["failures"], count)
            self.assertEqual(result[group]["unknown_answer_cost"], count)
            for key in ("supported", "withheld", "fallback", "strict_answers"):
                self.assertEqual(result[group][key], 0)
        for bad in (rows[:-1], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                packets(suite, [], bad)
        with self.assertRaisesRegex(ValueError, "mismatched_trials"):
            summarize(suite, rows, grades[:-1] + [grades[0]])
