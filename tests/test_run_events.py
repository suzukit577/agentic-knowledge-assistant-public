"""Check the order and disclosure limits of public stream events."""

import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

from rag_app.run_event_projection import TraceEventPublisher
from rag_app.run_events import PublicEventBuilder
from rag_app.workspace_models import PublicSource


class PublicEventBuilderTest(unittest.TestCase):
    """Build only documented public events and omit internal traces."""

    def setUp(self) -> None:
        self.builder = PublicEventBuilder(
            "req_0123456789abcdef0123456789abcdef",
            now=lambda: datetime(2026, 10, 4, 6, 0, tzinfo=UTC),
        )

    def test_sequences_typed_events_and_terminal_state(self) -> None:
        accepted = self.builder.accepted(None)
        preface = self.builder.preface(
            "2つの資料について、違いが分かるように比較してみます。"
        )
        stage = self.builder.stage("planning", "started", "planning_started")
        delta = self.builder.answer_delta("結論です。")
        completed = self.builder.completed(
            {"turn_id": "turn_0123456789abcdef0123456789abcdef"},
            "/api/v1/conversations/conv_x/turns/turn_x",
        )

        self.assertEqual(
            [
                accepted.sequence,
                preface.sequence,
                stage.sequence,
                delta.sequence,
                completed.sequence,
            ],
            [1, 2, 3, 4, 5],
        )
        self.assertEqual(accepted.as_dict()["protocol_version"], "3")
        self.assertEqual(preface.type, "assistant.preface")
        self.assertEqual(
            preface.as_dict()["message"],
            "2つの資料について、違いが分かるように比較してみます。",
        )
        self.assertEqual(stage.as_dict()["label"], "Choosing a research method")
        self.assertEqual(completed.type, "turn.completed")
        with self.assertRaises(RuntimeError):
            self.builder.stage("answer", "completed", "answer_completed")

    def test_preface_accepts_only_a_short_model_generated_message(self) -> None:
        """Reject empty or oversized model output at the public event boundary."""

        event = self.builder.preface("  関連する箇所を整理して調べます。  ")

        self.assertEqual(event.as_dict()["message"], "関連する箇所を整理して調べます。")
        with self.assertRaises(ValueError):
            self.builder.preface("")
        with self.assertRaises(ValueError):
            self.builder.preface("長" * 241)

    def test_source_projection_contains_only_public_fields(self) -> None:
        self.builder.accepted("conv_0123456789abcdef0123456789abcdef")
        event = self.builder.source(
            PublicSource(
                document_id="doc_" + "a" * 64,
                title="公開資料",
                publisher="デジタル庁",
                source_url="https://www.digital.go.jp/example",
                locator="page 2",
            )
        )

        serialized = event.as_dict()
        self.assertEqual(
            set(serialized["source"]),
            {"document_id", "title", "publisher", "source_url", "locator"},
        )
        self.assertNotIn("path", str(serialized).casefold())
        self.assertNotIn("content", str(serialized).casefold())

    def test_rejects_unlisted_label_and_caps_non_terminal_events(self) -> None:
        limited = PublicEventBuilder(
            "req_0123456789abcdef0123456789abcdef",
            max_progress_events=2,
        )
        self.assertIsNotNone(limited.accepted(None))
        self.assertIsNotNone(limited.stage("planning", "started", "planning_started"))
        self.assertIsNotNone(limited.stage("planning", "completed", "planning_done"))
        self.assertIsNone(limited.stage("planning", "started", "planning_started"))
        self.assertEqual(limited.answer_delta("回答").as_dict()["delta"], "回答")
        self.assertIsNotNone(
            limited.failed("timeout", "処理時間の上限に達しました。", True)
        )

        with self.assertRaises(ValueError):
            self.builder.stage("planning", "started", "model-generated-label")
        with self.assertRaises(ValueError):
            self.builder.stage(
                "planning",
                "started",
                "planning_started",
                "model-generated-reason",
            )

    def test_trace_projection_never_forwards_arguments_content_or_reasoning(
        self,
    ) -> None:
        source = PublicSource(
            document_id="doc_" + "a" * 64,
            title="公開資料",
            publisher="デジタル庁",
            source_url="https://www.digital.go.jp/example",
            locator="page 2",
        )
        document = SimpleNamespace(
            document_id=source.document_id,
            title=source.title,
            publisher=source.publisher,
            source_url=source.source_url,
        )
        snapshot = SimpleNamespace(resolve=lambda _document_id: document)
        published = []
        publisher = TraceEventPublisher(self.builder, snapshot, published.append)

        publisher(
            {
                "event": "tool_finished",
                "is_evidence": True,
                "arguments": {"path": "/private/secret"},
                "reasoning": "internal chain of thought",
                "content": "raw document body",
                "sources": [
                    {"document_id": source.document_id, "locator": source.locator}
                ],
            }
        )

        serialized = str(published)
        self.assertIn("source.discovered", serialized)
        for private_value in ("/private/secret", "chain of thought", "raw document"):
            self.assertNotIn(private_value, serialized)

    def test_projects_concrete_actions_and_fixed_react_reasons(self) -> None:
        """Explain actions and decisions with fixed terms and keep raw reasoning private."""

        snapshot = SimpleNamespace(resolve=lambda _document_id: None)
        published = []
        publisher = TraceEventPublisher(self.builder, snapshot, published.append)

        for record in (
            {
                "event": "planner_finished",
                "reason_code": "table_lookup",
            },
            {"event": "route_selected", "route": "spreadsheet"},
            {
                "event": "action_started",
                "tool": "inspect_workbook",
                "reason_code": "missing_requirements",
            },
            {
                "event": "tool_finished",
                "tool": "inspect_workbook",
                "result": {"ok": True, "sheets_count": 3},
            },
            {
                "event": "grading_finished",
                "requirements_covered": False,
                "conflict_detected": False,
                "can_improve": True,
                "missing_count": 2,
            },
            {
                "event": "replan_started",
                "reason_code": "missing_requirements",
            },
        ):
            publisher(record)

        labels = [event["label"] for event in published]
        reasons = [event.get("reason") for event in published]
        self.assertIn("Planned a check of table columns and values", labels)
        self.assertIn("Selected Excel analysis", labels)
        self.assertIn("Check sheets and columns", labels)
        self.assertIn("Check sheets and columns (3 results)", labels)
        self.assertIn("Identified 2 gaps in the evidence", labels)
        self.assertIn("Trying a different research method", labels)
        self.assertIn(
            "The previous search left part of the question unanswered.", reasons
        )

    def test_counts_in_progress_descriptions_use_english_plurals(self) -> None:
        """Distinguish action labels and counts for zero, one and multiple search hits."""

        for count, noun in ((0, "results"), (1, "result"), (2, "results")):
            event = self.builder.stage(
                "observing", "completed", "tool.default", count=count
            )
            self.assertEqual(
                event.as_dict()["label"], f"Check documents ({count} {noun})"
            )
        event = self.builder.stage(
            "observing", "completed", "retrieval_counted", count=1
        )
        self.assertEqual(event.as_dict()["label"], "Retrieved 1 relevant passage")

    def test_unknown_tool_name_is_not_exposed(self) -> None:
        """Use a generic label for unknown tools without exposing internal identifiers."""

        published = []
        publisher = TraceEventPublisher(
            self.builder,
            SimpleNamespace(resolve=lambda _document_id: None),
            published.append,
        )
        publisher(
            {
                "event": "action_started",
                "tool": "private_customer_lookup",
                "reason_code": "need_evidence",
            }
        )

        self.assertEqual(published[0]["label"], "Check documents")
        self.assertNotIn("private_customer_lookup", str(published))

    def test_trace_projection_caps_unique_sources(self) -> None:
        """Limit public source events to 20 even for large search results."""

        def resolve(document_id: str):
            return SimpleNamespace(
                document_id=document_id,
                title="公開資料",
                publisher=None,
                source_url=None,
            )

        published = []
        publisher = TraceEventPublisher(
            self.builder,
            SimpleNamespace(resolve=resolve),
            published.append,
        )
        publisher(
            {
                "event": "retrieval_finished",
                "sources": [
                    {"document_id": f"doc_{index:064x}", "page": index}
                    for index in range(25)
                ],
            }
        )

        source_events = [
            event for event in published if event["type"] == "source.discovered"
        ]
        self.assertEqual(len(source_events), 20)


if __name__ == "__main__":
    unittest.main()
