"""Check inputs, evaluate search rankings and save results atomically."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

from rag_app.corpus_manifest_models import CorpusManifest
from rag_app.hybrid_retrieval import HybridVectorStore
from rag_app.retrieval_evaluation_models import (
    RetrievalCase,
    RetrievalCaseResult,
    RetrievalMetrics,
    RetrievalRun,
    RetrievalSuite,
)
from rag_app.workspace_models import DocumentWorkspaceSnapshot

_RANKS = (1, 3, 5, 10)


def load_retrieval_suite(path: Path) -> tuple[RetrievalSuite, str]:
    """Load the evaluation JSON and return a digest for comparing query sets."""

    content = path.read_bytes()
    return (
        RetrievalSuite.model_validate_json(content),
        hashlib.sha256(content).hexdigest(),
    )


def validate_retrieval_target(
    suite: RetrievalSuite,
    manifest: CorpusManifest,
    snapshot: DocumentWorkspaceSnapshot,
) -> None:
    """Reject mismatched corpora or expected sources before calling the embedding API."""

    if (
        suite.corpus_id != manifest.corpus_id
        or suite.corpus_version != manifest.corpus_version
    ):
        raise ValueError("retrieval_evaluation_corpus_mismatch")
    available = {document.document_id for document in snapshot.documents}
    expected = {
        document_id
        for case in suite.cases
        for document_id in case.expected_document_ids
    }
    if missing := sorted(expected - available):
        raise ValueError(f"retrieval_evaluation_documents_missing:{','.join(missing)}")


def evaluate_case(
    case: RetrievalCase,
    retriever: HybridVectorStore,
) -> RetrievalCaseResult:
    """Compute both methods' metrics from one semantic embedding per query."""

    comparison = retriever.compare_rankings(case.query, k=10)
    semantic_ids = _document_ids(document for document, _score in comparison.semantic)
    hybrid_ids = _document_ids(candidate.document for candidate in comparison.fused)
    semantic_documents = [document for document, _score in comparison.semantic]
    hybrid_documents = [candidate.document for candidate in comparison.fused]
    return RetrievalCaseResult(
        case_id=case.case_id,
        category=case.category,
        split=case.split,
        expected_document_ids=case.expected_document_ids,
        semantic_document_ids=semantic_ids,
        hybrid_document_ids=hybrid_ids,
        semantic_chunk_coverage_at_10=_chunk_coverage(
            case,
            semantic_documents,
        ),
        hybrid_chunk_coverage_at_10=_chunk_coverage(
            case,
            hybrid_documents,
        ),
        semantic=rank_metrics(case.expected_document_ids, semantic_ids),
        hybrid=rank_metrics(case.expected_document_ids, hybrid_ids),
    )


def rank_metrics(expected: list[str], ranked: list[str]) -> RetrievalMetrics:
    """Convert chunk rankings into document recall, MRR and complete retrieval."""

    expected_set = set(expected)
    values: dict[str, float | bool] = {}
    for rank in _RANKS:
        found = expected_set.intersection(ranked[:rank])
        values[f"recall_at_{rank}"] = len(found) / len(expected_set)
        values[f"complete_at_{rank}"] = found == expected_set
    reciprocal_rank = next(
        (
            1.0 / rank
            for rank, value in enumerate(ranked, start=1)
            if value in expected_set
        ),
        0.0,
    )
    return RetrievalMetrics(reciprocal_rank=reciprocal_rank, **values)


def summarize_retrieval_run(run: RetrievalRun) -> dict[str, int | float]:
    """Evaluate quality criteria from macro averages and identifier match counts."""

    # Score held-out queries separately from the calibration set used for tuning weights.
    evaluation_results = [
        result for result in run.results if result.split == "evaluation"
    ]
    count = len(evaluation_results)
    if count == 0:
        raise ValueError("evaluation splitの検索結果がありません")
    summary: dict[str, int | float] = {
        "case_count": count,
        "calibration_case_count": len(run.results) - count,
    }
    for method in ("semantic", "hybrid"):
        metrics = [getattr(result, method) for result in evaluation_results]
        for rank in _RANKS:
            summary[f"{method}_recall_at_{rank}"] = round(
                sum(getattr(value, f"recall_at_{rank}") for value in metrics) / count,
                4,
            )
        summary[f"{method}_mrr"] = round(
            sum(value.reciprocal_rank for value in metrics) / count,
            4,
        )
        summary[f"{method}_chunk_coverage_at_10"] = round(
            sum(
                getattr(result, f"{method}_chunk_coverage_at_10")
                for result in evaluation_results
            )
            / count,
            4,
        )
    identifiers = [
        result for result in evaluation_results if result.category == "exact_identifier"
    ]
    summary["exact_identifier_case_count"] = len(identifiers)
    summary["exact_identifier_pass_count"] = sum(
        result.hybrid.complete_at_5 for result in identifiers
    )
    failures = 0
    if summary["hybrid_recall_at_5"] < summary["semantic_recall_at_5"]:
        failures += 1
    if summary["hybrid_mrr"] < summary["semantic_mrr"]:
        failures += 1
    if (
        summary["hybrid_chunk_coverage_at_10"]
        < summary["semantic_chunk_coverage_at_10"]
    ):
        failures += 1
    failures += len(identifiers) - int(summary["exact_identifier_pass_count"])
    summary["quality_failure_count"] = failures
    return summary


def write_retrieval_run(path: Path, run: RetrievalRun) -> None:
    """Save atomically to exclude partially written runs."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(run.model_dump(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _document_ids(documents) -> list[str]:
    values: list[str] = []
    for document in documents:
        document_id = document.metadata.get("document_id")
        if isinstance(document_id, str) and document_id not in values:
            values.append(document_id)
        if len(values) == 10:
            break
    return values


def _chunk_coverage(case: RetrievalCase, documents: list) -> float:
    """Return the fraction of expected documents with a top chunk containing the required terms."""

    matched = 0
    for expected in case.expected_chunks:
        terms = [_normalize_text(value) for value in expected.required_terms]
        if any(
            document.metadata.get("document_id") == expected.document_id
            and all(term in _normalize_text(document.page_content) for term in terms)
            for document in documents
        ):
            matched += 1
    return matched / len(case.expected_chunks)


def _normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


__all__ = [
    "evaluate_case",
    "load_retrieval_suite",
    "rank_metrics",
    "summarize_retrieval_run",
    "validate_retrieval_target",
    "write_retrieval_run",
]
