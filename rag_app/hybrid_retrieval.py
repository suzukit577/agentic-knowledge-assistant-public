"""Combine semantic and lexical rankings deterministically within one snapshot."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStore

from rag_app.lexical_retrieval import (
    LexicalIndex,
    lexical_tokens,
    normalize_lexical_text,
)
from rag_app.vector_filters import reject_unknown_kwargs
from rag_app.vector_store import NumpyVectorStore

RETRIEVAL_VERSION = "hybrid-char-ngram-weighted-rrf-v8"
# On eight calibration questions this value favored strong matches in either ranking over weak matches in both.
RRF_CONSTANT = 5
# Give identifiers found only by lexical search a chance to rank near the top.
# Favor semantic results slightly while keeping both methods influential.
SEMANTIC_RRF_WEIGHT = 1.1
LEXICAL_RRF_WEIGHT = 1.0
MAX_INTERNAL_CANDIDATES = 50
_LOCATOR_FIELDS = (
    "page",
    "page_label",
    "page_number",
    "row",
    "sheet_name",
    "slide_number",
)
_MULTI_DOCUMENT_TERMS = ("比較", "違い", "共通", "それぞれ", "複数", "横断")


@dataclass(frozen=True)
class RankedCandidate:
    """Keep only ranks needed for evaluation and omit paths and text digests."""

    document: Document
    semantic_rank: int | None
    lexical_rank: int | None
    fused_score: float
    original_index: int


@dataclass(frozen=True)
class RetrievalComparison:
    """Baseline and combined rankings from a single query embedding."""

    semantic: tuple[tuple[Document, float], ...]
    lexical: tuple[tuple[Document, float], ...]
    fused: tuple[RankedCandidate, ...]
    retrieval_version: str = RETRIEVAL_VERSION


class HybridVectorStore(VectorStore):
    """Adapt hybrid retrieval to the existing VectorStore contract."""

    def __init__(self, semantic_store: NumpyVectorStore) -> None:
        self._semantic_store = semantic_store
        # Build both indexes from the same document sequence to avoid mixing snapshots.
        self._lexical_index = LexicalIndex(semantic_store.documents)

    @property
    def embeddings(self) -> Embeddings:
        return self._semantic_store.embeddings

    @classmethod
    def from_texts(
        cls,
        texts: list[str],
        embedding: Embeddings,
        metadatas: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> HybridVectorStore:
        """Build a dense index and wrap it for the LangChain interface."""

        return cls(
            NumpyVectorStore.from_texts(
                texts,
                embedding,
                metadatas=metadatas,
                **kwargs,
            )
        )

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        *,
        filter: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[Document]:
        return [
            document
            for document, _score in self.similarity_search_with_score(
                query,
                k=k,
                filter=filter,
                **kwargs,
            )
        ]

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        *,
        filter: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[tuple[Document, float]]:
        """Map fused ranks to distances where lower values rank higher."""

        reject_unknown_kwargs(kwargs)
        comparison = self.compare_rankings(query, k=k, filter=filter)
        # Return ranks after prioritizing document numbers and limiting matches per document.
        return [
            (candidate.document, float(rank))
            for rank, candidate in enumerate(comparison.fused, start=1)
        ]

    def compare_rankings(
        self,
        query: str,
        *,
        k: int = 10,
        filter: dict[str, Any] | None = None,
    ) -> RetrievalComparison:
        """Use matching candidate limits for semantic and lexical search and combine the top k results."""

        if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k <= 10:
            raise ValueError("kには0以上10以下の整数を指定してください")
        normalized = normalize_lexical_text(query)
        if k == 0 or not normalized:
            return RetrievalComparison(semantic=(), lexical=(), fused=())
        candidate_count = min(MAX_INTERNAL_CANDIDATES, max(20, k * 4))
        semantic = self._semantic_store.semantic_similarity_search_with_score(
            query,
            k=candidate_count,
            filter=filter,
        )
        lexical = self._lexical_index.search(
            query,
            k=candidate_count,
            filter=filter,
        )
        fused = _fuse_rankings(semantic, lexical)
        if not _prioritize_first_hit(fused, normalized):
            _rerank_named_documents(fused, normalized)
        selected = _select_candidates(fused, k, normalized)
        _restore_semantic_documents(selected, fused, k)
        return RetrievalComparison(
            semantic=tuple(semantic[:k]),
            lexical=tuple(lexical[:k]),
            fused=tuple(selected),
        )

    def _select_relevance_score_fn(self):
        return lambda distance: 1.0 / (1.0 + distance)


def _fuse_rankings(
    semantic: list[tuple[Document, float]],
    lexical: list[tuple[Document, float]],
) -> list[RankedCandidate]:
    entries: dict[str, dict[str, Any]] = {}
    order = 0
    for source, results in (("semantic", semantic), ("lexical", lexical)):
        for rank, (document, score) in enumerate(results, start=1):
            if not math.isfinite(score):
                raise ValueError("検索scoreは有限値である必要があります")
            key = _chunk_key(document)
            entry = entries.get(key)
            if entry is None:
                entry = {
                    "document": document,
                    "semantic_rank": None,
                    "lexical_rank": None,
                    "original_index": order,
                }
                entries[key] = entry
                order += 1
            rank_field = f"{source}_rank"
            # Use only the best rank for a chunk that occurs more than once in the index.
            if entry[rank_field] is None:
                entry[rank_field] = rank
    candidates = []
    for entry in entries.values():
        semantic_rank = entry["semantic_rank"]
        lexical_rank = entry["lexical_rank"]
        # Keep semantic search as the baseline and use lexical ranks to supplement exact matches.
        fused_score = 0.0
        if semantic_rank is not None:
            fused_score += SEMANTIC_RRF_WEIGHT / (RRF_CONSTANT + semantic_rank)
        if lexical_rank is not None:
            fused_score += LEXICAL_RRF_WEIGHT / (RRF_CONSTANT + lexical_rank)
        candidates.append(
            RankedCandidate(
                document=entry["document"],
                semantic_rank=semantic_rank,
                lexical_rank=lexical_rank,
                fused_score=fused_score,
                original_index=entry["original_index"],
            )
        )
    candidates.sort(
        key=lambda item: (
            -item.fused_score,
            min(item.semantic_rank or 10**9, item.lexical_rank or 10**9),
            item.original_index,
        )
    )
    return candidates


def _document_codes(normalized: str) -> set[str]:
    """Extract alphanumeric document numbers and avoid matching partial identifiers."""

    return {
        token
        for token in re.findall(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", normalized)
        if any(char.isalpha() for char in token)
        and any(char.isdigit() for char in token)
    }


def _prioritize_first_hit(
    candidates: list[RankedCandidate], normalized_query: str
) -> bool:
    """Prioritize matching document numbers or promote the top semantic result and return False."""

    codes = _document_codes(normalized_query)
    first_semantic = None
    for index, candidate in enumerate(candidates):
        if candidate.semantic_rank == 1:
            first_semantic = index
        if codes:
            title = str(candidate.document.metadata.get("title") or "")
            if codes.intersection(_document_codes(normalize_lexical_text(title))):
                candidates.insert(0, candidates.pop(index))
                return True
    if first_semantic is not None:
        candidates.insert(0, candidates.pop(first_semantic))
    return False


def _rerank_named_documents(candidates: list[RankedCandidate], query: str) -> None:
    """Select a representative per requested document and favor contents pages when requested."""

    wants_outline = re.search(r"目次|章立て|章構成|見出し|第\d+章", query)
    named: dict[str, int] = {}
    outline_hits: dict[str, int] = {}
    query_terms = set(lexical_tokens(query))
    for index, hit in enumerate(candidates):
        meta = hit.document.metadata
        doc_id = meta.get("document_id")
        title = meta.get("title")
        if not isinstance(doc_id, str) or not doc_id or not isinstance(title, str):
            continue
        stem = re.sub(
            r"\.(?:docx|xlsx|xlsm|md|pdf|pptx|csv|txt)$",
            "",
            normalize_lexical_text(title),
        )
        name = re.sub(r"(?:標準)?テンプレート例?$", "", stem)
        if not name or _document_codes(name) or not lexical_tokens(name):
            continue
        if name not in query:
            if (
                wants_outline
                and meta.get("outline")
                and query_terms.intersection(lexical_tokens(name))
            ):
                outline_hits.setdefault(doc_id, index)
            continue
        if doc_id not in named:
            named[doc_id] = index
        elif (
            wants_outline
            and meta.get("outline")
            and not candidates[named[doc_id]].document.metadata.get("outline")
        ):
            named[doc_id] = index
    if not named:
        named = outline_hits
    if named:
        preferred = set(named.values())
        candidates[:] = [candidates[i] for i in named.values()] + [
            hit for i, hit in enumerate(candidates) if i not in preferred
        ]


def _select_candidates(
    candidates: list[RankedCandidate],
    k: int,
    normalized_query: str,
) -> list[RankedCandidate]:
    if not any(term in normalized_query for term in _MULTI_DOCUMENT_TERMS):
        return candidates[:k]
    maximum_per_document = max(2, math.ceil(k / 2))
    counts: dict[str, int] = {}
    selected: list[RankedCandidate] = []
    deferred: list[RankedCandidate] = []
    for candidate in candidates:
        document_id = str(candidate.document.metadata.get("document_id") or "")
        if counts.get(document_id, 0) >= maximum_per_document:
            deferred.append(candidate)
            continue
        selected.append(candidate)
        counts[document_id] = counts.get(document_id, 0) + 1
        if len(selected) == k:
            return selected
    selected.extend(deferred[: k - len(selected)])
    return selected


def _restore_semantic_documents(
    selected: list[RankedCandidate], candidates: list[RankedCandidate], k: int
) -> None:
    """Restore other documents from the semantic top k at the tail by replacing lower-ranked duplicate sources."""

    seen = set()
    repeats = []
    for index, candidate in enumerate(selected):
        document_id = candidate.document.metadata.get("document_id")
        if not isinstance(document_id, str) or not document_id:
            continue
        if document_id in seen:
            repeats.append(index)
        seen.add(document_id)
    if not repeats:
        return

    for candidate in sorted(candidates, key=lambda hit: hit.semantic_rank or math.inf):
        if (
            not repeats
            or candidate.semantic_rank is None
            or candidate.semantic_rank > k
        ):
            break
        document_id = candidate.document.metadata.get("document_id")
        if not isinstance(document_id, str) or not document_id or document_id in seen:
            continue
        # Replace from the end to preserve unprocessed positions and the best chunk for each document.
        selected.pop(repeats.pop())
        selected.append(candidate)
        seen.add(document_id)


def _chunk_key(document: Document) -> str:
    identity = [str(document.metadata.get("document_id") or document.id or "")]
    identity.extend(
        str(document.metadata.get(field) or "") for field in _LOCATOR_FIELDS
    )
    identity.append(hashlib.sha256(document.page_content.encode("utf-8")).hexdigest())
    return "\x1f".join(identity)


__all__ = [
    "MAX_INTERNAL_CANDIDATES",
    "RETRIEVAL_VERSION",
    "SEMANTIC_RRF_WEIGHT",
    "HybridVectorStore",
    "RankedCandidate",
    "RetrievalComparison",
]
