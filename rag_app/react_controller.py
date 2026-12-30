"""Enforce one ReAct action, allowed tools and stopping rules independently of model output."""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from rag_app.run_state import RunBudget

DecisionKind = Literal["act", "replan", "answer", "clarify", "stop"]
ReasonCode = Literal[
    "need_evidence",
    "missing_requirements",
    "low_relevance",
    "conflicting_evidence",
    "requirements_covered",
    "ambiguous_request",
    "budget_exhausted",
]


class ReActDecision(BaseModel):
    """One next action the executor can validate without interpreting free-form commands."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decision: DecisionKind
    tool_name: str | None = None
    arguments: dict[str, object] | None = None
    subquery: str | None = Field(default=None, max_length=500)
    reason_code: ReasonCode

    @model_validator(mode="after")
    def validate_shape(self) -> ReActDecision:
        """Reject ambiguous commands that mix fields from different action types."""

        if self.decision == "act":
            if (
                not self.tool_name
                or self.arguments is None
                or self.subquery is not None
            ):
                raise ValueError("act requires only tool_name and arguments")
        elif self.decision == "replan":
            if (
                not self.subquery
                or self.tool_name is not None
                or self.arguments is not None
            ):
                raise ValueError("replan requires only subquery")
        elif any(
            value is not None
            for value in (self.tool_name, self.arguments, self.subquery)
        ):
            raise ValueError("terminal decision must not contain action fields")
        return self


class ReActController:
    """Restrict model proposals to existing tools and the remaining run budget."""

    def __init__(
        self, allowed_tools: set[str], budget: RunBudget | None = None
    ) -> None:
        self.allowed_tools = frozenset(allowed_tools)
        self.budget = budget or RunBudget()
        self._action_fingerprints: set[str] = set()
        self._subqueries: set[str] = set()

    def apply(self, decision: ReActDecision) -> None:
        """Register the decision before execution and stop on duplicates or budget overruns."""

        if decision.decision == "act":
            # Use runtime guards even after Pydantic validation because optimization can remove assertions.
            if decision.tool_name is None or decision.arguments is None:
                raise ValueError("validated act decision is incomplete")
            if decision.tool_name not in self.allowed_tools:
                raise ValueError("tool is not allowed by the current plan")
            fingerprint = _action_fingerprint(decision.tool_name, decision.arguments)
            if fingerprint in self._action_fingerprints:
                raise RuntimeError("duplicate action is not allowed")
            self.budget.consume_action()
            self._action_fingerprints.add(fingerprint)
        elif decision.decision == "replan":
            if decision.subquery is None:
                raise ValueError("validated replan decision is incomplete")
            normalized = " ".join(decision.subquery.split()).casefold()
            if normalized in self._subqueries:
                raise RuntimeError("duplicate replan is not allowed")
            if len(self._subqueries) >= self.budget.subqueries_limit:
                raise RuntimeError("subquery budget exhausted")
            self.budget.consume_replan()
            self._subqueries.add(normalized)


def _action_fingerprint(tool_name: str, arguments: dict[str, object]) -> str:
    """Treat equivalent tool calls as identical regardless of dictionary order."""

    serialized = json.dumps(
        {"tool": tool_name, "arguments": arguments},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
