"""Test ReAct decision schemas, permitted actions and stopping budgets."""

import unittest

from pydantic import ValidationError

from rag_app.react_controller import ReActController, ReActDecision
from rag_app.run_state import RunBudget


class ReActControllerTest(unittest.TestCase):
    """Enforce one tool action at a time with explicit limits."""

    def test_accepts_one_allowed_action_and_unique_replan(self) -> None:
        controller = ReActController(
            {"search", "inspect"},
            RunBudget(actions_remaining=2, replans_remaining=1),
        )
        action = ReActDecision(
            decision="act",
            tool_name="search",
            arguments={"query": "調達"},
            reason_code="need_evidence",
        )
        controller.apply(action)
        controller.apply(
            ReActDecision(
                decision="replan",
                subquery="運用工程の調達条件",
                reason_code="missing_requirements",
            )
        )
        self.assertEqual(controller.budget.actions_remaining, 1)
        self.assertEqual(controller.budget.replans_remaining, 0)

    def test_rejects_unknown_duplicate_and_budget_exhaustion(self) -> None:
        controller = ReActController(
            {"search"},
            RunBudget(actions_remaining=1, replans_remaining=0),
        )
        with self.assertRaises(ValueError):
            controller.apply(
                ReActDecision(
                    decision="act",
                    tool_name="shell",
                    arguments={},
                    reason_code="need_evidence",
                )
            )
        action = ReActDecision(
            decision="act",
            tool_name="search",
            arguments={"query": "同じ"},
            reason_code="need_evidence",
        )
        controller.apply(action)
        with self.assertRaises(RuntimeError):
            controller.apply(action)
        with self.assertRaises(RuntimeError):
            controller.apply(
                ReActDecision(
                    decision="act",
                    tool_name="search",
                    arguments={"query": "別"},
                    reason_code="need_evidence",
                )
            )

    def test_strict_schema_rejects_mixed_or_multiple_actions(self) -> None:
        with self.assertRaises(ValidationError):
            ReActDecision(
                decision="answer",
                tool_name="search",
                arguments={},
                reason_code="requirements_covered",
            )
        with self.assertRaises(ValidationError):
            ReActDecision(
                decision="act",
                tool_name="search",
                arguments={},
                subquery="余分な再検索",
                reason_code="need_evidence",
            )


if __name__ == "__main__":
    unittest.main()
