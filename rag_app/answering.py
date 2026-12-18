"""検索結果から回答候補を作り、Verifier後のRouting結果へ確定する"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from langchain_core.vectorstores import VectorStore

from rag_app.agents.runtime import AgentAnswer
from rag_app.agents.verifier import verify_answer
from rag_app.evidence_store import EvidenceStore
from rag_app.run_stream import has_time_to_repeat
from rag_app.settings import UNKNOWN_ANSWER
from rag_app.trace import emit_trace


@dataclass(frozen=True)
class RoutingResult:
    """1質問の最終回答と採用route"""

    route: str
    answer: str
    reason: str
    source_ids: tuple[str, ...] | None = None
    evidence_ids: tuple[str, ...] | None = None


def answer_with_baseline_rag(
    question: str,
    search_query: str,
    vector_store: VectorStore,
    baseline_chain,
    model,
) -> RoutingResult:
    """Plannerが失敗した場合も上位5chunkだけで安全に回答を試みる"""

    emit_trace("route_selected", route="baseline_rag")
    documents = vector_store.similarity_search(search_query, k=5)
    sources = [_source_metadata(document.metadata) for document in documents]
    context = "\n\n---\n\n".join(
        f"[title: {source['title']}]\n{document.page_content}"
        for document, source in zip(documents, sources, strict=True)
    )
    try:
        payload = json.loads(
            baseline_chain.invoke({"question": question, "context": context}).content
        )
        answer = payload["answer"]
        reason = payload["reason"]
    except (AttributeError, json.JSONDecodeError, KeyError, TypeError):
        return fallback_result("baseline_rag", "回答JSONを検証できませんでした")
    if not isinstance(answer, str) or not isinstance(reason, str):
        return fallback_result("baseline_rag", "回答JSONを検証できませんでした")
    evidence_store = EvidenceStore()
    evidence_store.add(
        {
            "ok": True,
            "result_count": len(documents),
            "chunks": [
                {
                    "document_id": document.metadata.get("document_id"),
                    "title": document.metadata.get("title"),
                    # 同じ文書の複数chunkをVerifierが位置単位で区別できるようにする
                    "locator": source.get("locator"),
                    "content": document.page_content,
                }
                for document, source in zip(documents, sources, strict=True)
            ],
        },
        sources=sources,
    )
    trace_sources = [
        {**item["source"], "evidence_id": item["evidence_id"]}
        for item in evidence_store.snapshot()
        if isinstance(item.get("source"), dict)
    ]
    emit_trace(
        "retrieval_finished",
        result_count=len(documents),
        sources=trace_sources,
    )
    candidate = AgentAnswer(
        # 箇条書きや表の改行は回答の意味を持つため、前後の空白だけを除く
        answer=answer.replace("\r\n", "\n").replace("\r", "\n").strip(),
        reason=reason,
        evidence=evidence_store.snapshot(),
    )
    return finish_candidate(
        "baseline_rag",
        question,
        candidate,
        model,
        "Answer Verifierが候補回答を受理できませんでした",
    )


def finish_candidate(
    route: str,
    question: str,
    candidate: AgentAnswer | None,
    model,
    fallback_reason: str,
    retry_candidate: Callable[[str], AgentAnswer | None] | None = None,
    *,
    investigation_started_at: float | None = None,
) -> RoutingResult:
    """検証に失敗した場合は最大1回再調査し、受理した回答だけを返す"""

    rejection_reasons: list[str] = []
    verified = (
        None
        if candidate is None
        else verify_answer(
            question,
            candidate,
            model,
            on_reject=rejection_reasons.append,
        )
    )
    if candidate is not None and verified is None and retry_candidate is not None:
        if investigation_started_at is not None and not has_time_to_repeat(
            investigation_started_at
        ):
            return fallback_result(
                route, "根拠が不足し、複数の調査を繰り返す時間が残っていません"
            )
        retry_query = (
            "前回の回答候補を支える根拠が不足しました。"
            "同じ行動を繰り返さず、質問の未確認条件を別の資料または処理で確認してください。"
            f" 検証理由: {rejection_reasons[-1] if rejection_reasons else 'unknown'}"
        )
        emit_trace(
            "replan_started",
            reason_code="verifier_rejected",
            subquery=retry_query,
        )
        retried = retry_candidate(retry_query)
        verified = None if retried is None else verify_answer(question, retried, model)
    return (
        accepted_result(route, verified)
        if verified is not None
        else fallback_result(route, fallback_reason)
    )


def accepted_result(route: str, answer: AgentAnswer) -> RoutingResult:
    """受理済み回答をtraceと返却値へ同時に確定する"""

    emit_trace(
        "answer_finalized",
        route=route,
        answer=answer.answer,
        reason=answer.reason,
        source_ids=answer.source_ids,
        evidence_ids=answer.citation_evidence_ids,
    )
    return RoutingResult(
        route=route,
        answer=answer.answer,
        reason=answer.reason,
        source_ids=answer.source_ids,
        evidence_ids=answer.citation_evidence_ids,
    )


def fallback_result(route: str, reason: str) -> RoutingResult:
    """根拠不足を推測で埋めず共通の不明回答へ確定する"""

    emit_trace("answer_fallback", route=route, answer=UNKNOWN_ANSWER, reason=reason)
    return RoutingResult(
        route=route,
        answer=UNKNOWN_ANSWER,
        reason=reason,
        source_ids=(),
        evidence_ids=(),
    )


def _source_metadata(metadata: dict) -> dict:
    source = {
        "document_id": metadata.get("document_id"),
        "title": metadata.get("title") or "文書",
        "publisher": metadata.get("publisher"),
        "source_url": metadata.get("source_url"),
    }
    page = metadata.get("page")
    if isinstance(page, int):
        source["locator"] = f"page {page + 1}"
    return source
