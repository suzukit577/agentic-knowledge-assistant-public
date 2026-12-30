"""Verify ReAct state transitions and budgets."""

import unittest
from unittest.mock import patch

from rag_app.run_state import RunBudget
from rag_app.run_stream import (
    CancellationToken,
    RunCancelledError,
    RunDeadlineExceededError,
    RunEventChannel,
    cancellation_scope,
    provider_timeout_seconds,
    raise_if_cancelled,
)


class RunBudgetTest(unittest.TestCase):
    """Check runtime budget consumption and cancellation boundaries."""

    def test_defaults_and_budget_consumption(self) -> None:
        budget = RunBudget()
        self.assertEqual(
            (
                budget.actions_remaining,
                budget.replans_remaining,
                budget.subqueries_limit,
            ),
            (8, 2, 3),
        )
        budget.consume_action()
        budget.consume_replan()
        self.assertEqual((budget.actions_remaining, budget.replans_remaining), (7, 1))

    def test_rejects_budget_exhaustion(self) -> None:
        budget = RunBudget(actions_remaining=1, replans_remaining=0)
        budget.consume_action()
        with self.assertRaises(RuntimeError):
            budget.consume_action()
        with self.assertRaises(RuntimeError):
            budget.consume_replan()

    def test_cancellation_and_channel_are_terminal(self) -> None:
        token = CancellationToken()
        channel = RunEventChannel(token=token)
        channel.publish({"type": "run.accepted"})
        channel.close()
        self.assertEqual(list(channel), [{"type": "run.accepted"}])

        token.cancel()
        with self.assertRaises(RunCancelledError):
            token.raise_if_cancelled()
        with self.assertRaises(RuntimeError):
            channel.publish({"type": "stage.updated"})

    def test_wall_clock_deadline_is_checked_at_safe_boundaries(self) -> None:
        with (
            patch("rag_app.run_stream.monotonic", side_effect=[10.0, 12.0]),
            cancellation_scope(None, timeout_seconds=1.0),
            self.assertRaises(RunDeadlineExceededError),
        ):
            raise_if_cancelled()

    def test_provider_timeout_is_capped_by_remaining_turn_time(self) -> None:
        with (
            patch("rag_app.run_stream.monotonic", side_effect=[10.0, 11.5]),
            cancellation_scope(None, timeout_seconds=3.0),
        ):
            self.assertEqual(provider_timeout_seconds(120), 1.0)

        self.assertEqual(provider_timeout_seconds(30), 30)


if __name__ == "__main__":
    unittest.main()
