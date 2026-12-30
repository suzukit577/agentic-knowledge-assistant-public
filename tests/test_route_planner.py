"""Verify limits and available capabilities for model-generated research plans."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pydantic import ValidationError

from rag_app.route_planner import QueryPlan, plan_question
from rag_app.workspace_models import DocumentCapability


class _StructuredModel:
    """Record the options passed to the structured output API."""

    def __init__(self, value) -> None:
        self.value = value
        self.options = None
        self.messages = None

    def with_structured_output(self, schema, **options):
        self.options = (schema, options)
        return self

    def invoke(self, messages):
        self.messages = messages
        return self.value


class RoutePlannerTest(unittest.TestCase):
    """Reject unknown tools and unbounded subqueries before execution."""

    def setUp(self) -> None:
        self.snapshot = SimpleNamespace(
            documents=(
                SimpleNamespace(
                    extension=".pdf",
                    capabilities=frozenset(
                        {
                            DocumentCapability.SEMANTIC_SEARCH,
                            DocumentCapability.TEXT_INSPECTION,
                        }
                    ),
                ),
            )
        )

    def test_model_schema_is_independent_of_source_documentation(self) -> None:
        """Preserve the model's input when a planner docstring changes."""
        schema = QueryPlan.model_json_schema()
        self.assertEqual(
            schema["$defs"]["DocumentCapability"]["description"],
            "Plannerへ公開してよいread-only処理能力",
        )
        with patch.object(QueryPlan, "__doc__", "Updated developer documentation."):
            self.assertEqual(QueryPlan.model_json_schema(), schema)

    def test_rejects_unknown_capability_and_extra_fields(self) -> None:
        base = {
            "intent": "search",
            "required_capabilities": ["semantic_search"],
            "document_scope": "workspace",
            "subqueries": ["要件定義"],
            "answer_format": "concise",
            "needs_clarification": False,
            "reason_code": "semantic_lookup",
        }
        with self.assertRaises(ValidationError):
            QueryPlan.model_validate(
                {**base, "required_capabilities": ["shell_execution"]}
            )
        with self.assertRaises(ValidationError):
            QueryPlan.model_validate({**base, "unexpected": True})

    def test_rejects_more_than_three_or_too_long_subqueries(self) -> None:
        base = {
            "intent": "search",
            "required_capabilities": ["semantic_search"],
            "document_scope": "workspace",
            "answer_format": "concise",
            "needs_clarification": False,
            "reason_code": "semantic_lookup",
        }
        with self.assertRaises(ValidationError):
            QueryPlan.model_validate({**base, "subqueries": ["a", "b", "c", "d"]})
        with self.assertRaises(ValidationError):
            QueryPlan.model_validate({**base, "subqueries": ["x" * 501]})

    def test_accepts_bounded_plan_with_available_capability(self) -> None:
        expected = QueryPlan(
            intent="search",
            required_capabilities=["semantic_search"],
            document_scope="workspace",
            subqueries=["要件定義"],
            answer_format="concise",
            needs_clarification=False,
            reason_code="semantic_lookup",
        )
        model = _StructuredModel(expected)

        result = plan_question("要件定義で行うことは？", self.snapshot, model)

        self.assertEqual(result, expected)
        schema, options = model.options
        self.assertIs(schema, QueryPlan)
        self.assertEqual(options, {"method": "json_schema", "strict": True})
        self.assertIn(
            "資料名や文書IDがないことだけを理由に確認質問へ戻さない",
            model.messages[0].content,
        )

    def test_returns_none_for_unavailable_capability_or_schema_failure(self) -> None:
        unavailable = QueryPlan(
            intent="inspect_table",
            required_capabilities=["table_analysis"],
            document_scope="single",
            subqueries=[],
            answer_format="table",
            needs_clarification=False,
            reason_code="table_lookup",
        )

        self.assertIsNone(
            plan_question("表を見て", self.snapshot, _StructuredModel(unavailable))
        )
        failing_model = Mock()
        failing_model.with_structured_output.side_effect = ValueError("bad schema")
        self.assertIsNone(plan_question("質問", self.snapshot, failing_model))

    def test_clarification_does_not_require_a_tool(self) -> None:
        plan = QueryPlan(
            intent="search",
            required_capabilities=[],
            document_scope="workspace",
            subqueries=[],
            answer_format="concise",
            needs_clarification=True,
            reason_code="ambiguous_request",
        )

        self.assertEqual(
            plan_question("それを確認して", self.snapshot, _StructuredModel(plan)),
            plan,
        )


if __name__ == "__main__":
    unittest.main()
