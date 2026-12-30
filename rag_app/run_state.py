"""Manage the investigation limits enforced by the ReAct controller."""

from dataclasses import dataclass


@dataclass
class RunBudget:
    """Share cost and stopping limits across ReAct actions."""

    actions_remaining: int = 8
    replans_remaining: int = 2
    subqueries_limit: int = 3

    def __post_init__(self) -> None:
        if (
            min(
                self.actions_remaining,
                self.replans_remaining,
                self.subqueries_limit,
            )
            < 0
        ):
            raise ValueError("run budget must not be negative")

    def consume_action(self) -> None:
        if self.actions_remaining <= 0:
            raise RuntimeError("action budget exhausted")
        self.actions_remaining -= 1

    def consume_replan(self) -> None:
        if self.replans_remaining <= 0:
            raise RuntimeError("replan budget exhausted")
        self.replans_remaining -= 1
