"""Choose an allowed route from the plan and verify the final answer."""

from time import monotonic

from langchain_core.vectorstores import VectorStore

from rag_app.agent_composition import (
    answer_composite_question,
    needs_composition,
    run_specialist,
    specialist_families,
)
from rag_app.agents.multi_document import answer_multi_document_question
from rag_app.agents.runtime import AgentAnswer
from rag_app.answering import (
    RoutingResult,
    accepted_result,
    answer_with_baseline_rag,
    fallback_result,
    finish_candidate,
)
from rag_app.route_planner import plan_question
from rag_app.route_rules import requests_structural_diff
from rag_app.trace import emit_trace
from rag_app.workspace_models import DocumentWorkspaceSnapshot


def route_question(
    question: str,
    *,
    snapshot: DocumentWorkspaceSnapshot,
    vector_store: VectorStore,
    model,
    baseline_chain,
) -> RoutingResult:
    """Plan the question and run only read-only agents on the snapshot."""

    plan = plan_question(question, snapshot, model)
    if plan is None:
        # On transient planner failure, restrict retrieval to the same local index.
        return answer_with_baseline_rag(
            question,
            question,
            vector_store,
            baseline_chain,
            model,
        )
    if plan.needs_clarification:
        emit_trace("route_selected", route="planner_clarification")
        return accepted_result(
            "planner_clarification",
            AgentAnswer(
                answer="What would you like to check, and which conditions should I use?",
                reason="質問だけでは調査内容を一意に決められませんでした",
            ),
        )

    required = set(plan.required_capabilities)
    if plan.intent == "compare" and requests_structural_diff(question):
        emit_trace("route_selected", route="multi_document")
        candidate = answer_multi_document_question(
            question,
            tuple(plan.subqueries),
            snapshot,
            model,
            answer_format=plan.answer_format,
        )
        return finish_candidate(
            "multi_document",
            question,
            candidate,
            model,
            "Multi-document Agentが十分な根拠を取得できませんでした",
            retry_candidate=lambda retry: answer_multi_document_question(
                question,
                (*plan.subqueries, retry),
                snapshot,
                model,
                answer_format=plan.answer_format,
            ),
        )
    if needs_composition(required, plan.intent):
        emit_trace("route_selected", route="composite")
        investigation_started_at = monotonic()
        candidate = answer_composite_question(
            question,
            tuple(plan.subqueries),
            required,
            plan.intent,
            snapshot,
            vector_store,
            model,
            plan.answer_format,
        )
        return finish_candidate(
            "composite",
            question,
            candidate,
            model,
            "複数の専門調査を統合できるだけの根拠を取得できませんでした",
            investigation_started_at=investigation_started_at,
            retry_candidate=lambda retry: answer_composite_question(
                question,
                (*plan.subqueries, retry),
                required,
                plan.intent,
                snapshot,
                vector_store,
                model,
                plan.answer_format,
            ),
        )
    # Use cross-document text search for conceptual comparisons without structural differences.
    families = (
        ("retrieval",)
        if plan.intent == "compare"
        else specialist_families(required, plan.intent)
    )
    if len(families) == 1:
        family = families[0]
        outcome = run_specialist(
            family,
            question,
            tuple(plan.subqueries),
            snapshot,
            vector_store,
            model,
            plan.answer_format,
        )
        if outcome is None and family == "table":
            return accepted_result(
                "planner_clarification",
                AgentAnswer(
                    answer="Which table entries and filter conditions should I check?",
                    reason="質問内容から関連する表を決められませんでした",
                ),
            )
        if outcome is not None:
            emit_trace("route_selected", route=outcome.route)
            return finish_candidate(
                outcome.route,
                question,
                outcome.candidate,
                model,
                f"{outcome.route} Agentが十分な根拠を取得できませんでした",
                retry_candidate=lambda retry: _retry_specialist(
                    family,
                    question,
                    (*plan.subqueries, retry),
                    snapshot,
                    vector_store,
                    model,
                    plan.answer_format,
                ),
            )

    # Register specialists for tables, images and other formats explicitly. Never infer unknown tools.
    emit_trace("route_selected", route="unsupported_plan")
    return fallback_result(
        "unsupported_plan",
        f"{plan.intent}に必要な専門toolはまだ接続されていません",
    )


def _retry_specialist(
    family: str,
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    vector_store,
    model,
    answer_format,
) -> AgentAnswer | None:
    """Retry verification through the same specialist registry used for the first attempt."""

    outcome = run_specialist(
        family,
        question,
        search_queries,
        snapshot,
        vector_store,
        model,
        answer_format,
    )
    return None if outcome is None else outcome.candidate


__all__ = ["route_question"]
