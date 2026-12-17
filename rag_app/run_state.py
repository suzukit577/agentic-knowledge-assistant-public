"""ReAct controllerが実際に消費する調査上限を管理する"""

from dataclasses import dataclass


@dataclass
class RunBudget:
    """自由度を費用・停止条件へ変換するReAct共通budget"""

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
