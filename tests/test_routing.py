"""Distinguish semantic comparisons from changes between versions when routing."""

import unittest
from unittest.mock import patch

from rag_app.agent_composition import SpecialistOutcome
from rag_app.agents.runtime import AgentAnswer
from rag_app.answering import RoutingResult
from rag_app.route_planner import QueryPlan
from rag_app.route_rules import requests_structural_diff
from rag_app.routing import route_question
from rag_app.workspace_models import DocumentCapability


class RoutingTest(unittest.TestCase):
    """Check the choice between general search and structural comparison."""

    def test_detects_only_structural_diff_requests(self) -> None:
        self.assertTrue(requests_structural_diff("旧版と新版の変更点を教えて"))
        self.assertTrue(requests_structural_diff("2つの資料の差分を確認して"))
        self.assertFalse(requests_structural_diff("DS-100とDS-110の役割の違いは？"))
        self.assertFalse(requests_structural_diff("2つの指針を比較して"))

    def test_routes_cross_format_plan_to_composite_agent(self) -> None:
        plan = QueryPlan(
            intent="search",
            required_capabilities=[
                DocumentCapability.TABLE_ANALYSIS,
                DocumentCapability.SEMANTIC_SEARCH,
            ],
            document_scope="multiple",
            subqueries=["表の数値", "本文の条件"],
            answer_format="comparison",
            needs_clarification=False,
            reason_code="semantic_lookup",
        )
        candidate = AgentAnswer("統合候補", "複数形式の根拠")
        expected = RoutingResult("composite", "確定回答", "検証済み")

        with (
            patch("rag_app.routing.plan_question", return_value=plan),
            patch(
                "rag_app.routing.answer_composite_question",
                return_value=candidate,
            ) as composite,
            patch("rag_app.routing.finish_candidate", return_value=expected),
            patch("rag_app.routing.run_specialist") as specialist,
        ):
            result = route_question(
                "表と本文を照合して",
                snapshot=object(),
                vector_store=object(),
                model=object(),
                baseline_chain=object(),
            )

        self.assertEqual(result, expected)
        composite.assert_called_once()
        specialist.assert_not_called()

    def test_routes_single_semantic_capability_to_retrieval_agent(self) -> None:
        plan = QueryPlan(
            intent="search",
            required_capabilities=[DocumentCapability.SEMANTIC_SEARCH],
            document_scope="workspace",
            subqueries=["申請条件"],
            answer_format="concise",
            needs_clarification=False,
            reason_code="semantic_lookup",
        )
        candidate = AgentAnswer("検索候補", "本文の根拠")
        expected = RoutingResult("retrieval", "確定回答", "検証済み")

        with (
            patch("rag_app.routing.plan_question", return_value=plan),
            patch(
                "rag_app.routing.run_specialist",
                return_value=SpecialistOutcome("retrieval", candidate),
            ) as specialist,
            patch("rag_app.routing.finish_candidate", return_value=expected),
            patch("rag_app.routing.answer_composite_question") as composite,
        ):
            result = route_question(
                "申請条件を教えて",
                snapshot=object(),
                vector_store=object(),
                model=object(),
                baseline_chain=object(),
            )

        self.assertEqual(result, expected)
        specialist.assert_called_once()
        composite.assert_not_called()


if __name__ == "__main__":
    unittest.main()
