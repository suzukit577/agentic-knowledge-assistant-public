"""Project internal traces into public agent activities with reasons."""

from dataclasses import dataclass

from rag_app.public_activity_catalog import (
    known_plan_reason,
    known_reason,
    label_template,
    plan_label_key,
    reason_text,
    route_label_key,
    tool_label_key,
)


@dataclass(frozen=True)
class PublicActivity:
    """One activity described using only approved terms."""

    stage: str
    status: str
    label_key: str
    reason_key: str | None = None
    count: int | None = None


def describe_activity(activity: PublicActivity) -> tuple[str, str | None]:
    """Build display labels and reasons from approved terms and integers."""

    try:
        label = label_template(activity.label_key)
        reason = reason_text(activity.reason_key) if activity.reason_key else None
    except KeyError as error:
        # Reject unknown keys immediately to avoid exposing arbitrary model text.
        raise ValueError("unknown public activity key") from error
    count = activity.count if activity.count is not None else 0
    suffix = "" if count == 1 else "s"
    if "{count}" in label:
        label = label.format(count=count, suffix=suffix)
    elif activity.count is not None:
        label = f"{label} ({count} result{suffix})"
    return label, reason


def project_trace_activity(record: dict) -> PublicActivity | None:
    """Project sanitized traces onto public states, actions and reasons."""

    event = record.get("event")
    fixed = {
        "contextualizer_started": ("context", "started", "context_started", None),
        "contextualizer_failed": ("context", "completed", "context_fallback", None),
        "planner_started": ("planning", "started", "planning_started", None),
        "planner_failed": (
            "planning",
            "completed",
            "planning_fallback",
            "route_selected",
        ),
        "grading_started": ("grading", "started", "grading_started", None),
        "verifier_started": (
            "verification",
            "started",
            "verification_started",
            "verification",
        ),
        "verifier_finished": (
            "verification",
            "completed",
            "verification_done",
            None,
        ),
        "verifier_rejected": (
            "verification",
            "failed",
            "verification_failed",
            "verification",
        ),
        "answer_finalized": ("answer", "completed", "answer_completed", None),
        "answer_fallback": ("answer", "completed", "fallback_completed", None),
        "clarification_requested": (
            "answer",
            "completed",
            "clarification_completed",
            None,
        ),
        "agent_failed": ("acting", "failed", "agent_failed", None),
    }
    if event in fixed:
        stage, status, label_key, reason_key = fixed[event]
        return PublicActivity(stage, status, label_key, reason_key)
    if event == "contextualizer_finished":
        label = (
            "context_clarify" if record.get("action") == "clarify" else "context_done"
        )
        return PublicActivity("context", "completed", label)
    if event == "planner_finished":
        reason_code = record.get("reason_code")
        label = plan_label_key(reason_code)
        reason = f"plan_{reason_code}" if known_plan_reason(reason_code) else None
        return PublicActivity("planning", "completed", label, reason)
    if event == "route_selected":
        label = route_label_key(record.get("route"))
        return PublicActivity("planning", "completed", label, "route_selected")
    if event in {"action_started", "tool_failed", "tool_finished"}:
        return _tool_activity(record, event)
    if event == "retrieval_finished":
        count = _safe_count(record.get("result_count"))
        label = "retrieval_counted" if count is not None else "retrieval_done"
        return PublicActivity("observing", "completed", label, count=count)
    if event == "grading_finished":
        return _grade_activity(record)
    if event == "replan_started":
        reason = _reason_key(record.get("reason_code"))
        return PublicActivity("planning", "started", "replan_started", reason)
    return None


def _tool_activity(record: dict, event: object) -> PublicActivity:
    label_key = tool_label_key(record.get("tool"))
    if event == "action_started":
        return PublicActivity(
            "acting",
            "started",
            label_key,
            _reason_key(record.get("reason_code")) or "need_evidence",
        )
    result = record.get("result")
    succeeded = (
        event == "tool_finished"
        and isinstance(result, dict)
        and result.get("ok") is True
    )
    return PublicActivity(
        "observing",
        "completed" if succeeded else "failed",
        label_key,
        None if succeeded else "tool_failed",
        _result_count(result) if succeeded else None,
    )


def _grade_activity(record: dict) -> PublicActivity:
    if (
        record.get("requirements_covered") is True
        and record.get("conflict_detected") is not True
    ):
        return PublicActivity(
            "grading", "completed", "grade_ready", "requirements_covered"
        )
    if record.get("conflict_detected") is True:
        return PublicActivity(
            "grading", "completed", "grade_conflict", "conflicting_evidence"
        )
    if record.get("can_improve") is True:
        count = _safe_count(record.get("missing_count"))
        label = "grade_missing_counted" if count is not None else "grade_missing"
        reason = (
            "low_relevance"
            if record.get("relevant") is False
            else "missing_requirements"
        )
        return PublicActivity("grading", "completed", label, reason, count)
    return PublicActivity("grading", "completed", "grade_stop", "budget_exhausted")


def _reason_key(value: object) -> str | None:
    return value if isinstance(value, str) and known_reason(value) else None


def _result_count(result: object) -> int | None:
    if not isinstance(result, dict):
        return None
    for key in (
        "result_count",
        "matched_count",
        "filtered_row_count",
        "match_count",
        "chunks_count",
        "results_count",
        "documents_count",
        "workbooks_count",
        "sheets_count",
        "cells_count",
        "facts_count",
        "values_count",
        "events_count",
    ):
        count = _safe_count(result.get(key))
        if count is not None:
            return count
    return None


def _safe_count(value: object) -> int | None:
    return (
        value
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0
        else None
    )
