"""Provide Japanese lexical search for documents in the same snapshot."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.documents import Document

from rag_app.vector_filters import metadata_matches, parse_filter

_ASCII_TOKEN = re.compile(r"[a-z0-9]+(?:[-_./][a-z0-9]+)*")
_JAPANESE_TOKEN = re.compile(r"[ぁ-んァ-ヶ一-龠々〆ヵヶー]+")
_ASCII_SEPARATOR = re.compile(r"[-_./]")
_TITLE_BOOST = 2.0
_K1 = 1.2
_B = 0.75


def normalize_lexical_text(value: str) -> str:
    """Normalize character width, letter case and whitespace."""

    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def lexical_tokens(value: str) -> tuple[str, ...]:
    """Extract Japanese substrings and ASCII identifiers without a morphological dictionary."""

    normalized = normalize_lexical_text(value)
    tokens: list[str] = []
    for match in _JAPANESE_TOKEN.finditer(normalized):
        segment = match.group(0)
        for size in (2, 3):
            tokens.extend(
                segment[index : index + size]
                for index in range(max(0, len(segment) - size + 1))
            )
    for match in _ASCII_TOKEN.finditer(normalized):
        identifier = match.group(0)
        tokens.append(identifier)
        parts = [part for part in _ASCII_SEPARATOR.split(identifier) if part]
        tokens.extend(parts)
        compact = _ASCII_SEPARATOR.sub("", identifier)
        if compact != identifier:
            tokens.append(compact)
    return tuple(tokens)


@dataclass(frozen=True)
class _LexicalDocument:
    """Token statistics per document to avoid parsing it again at query time."""

    document: Document
    weighted_counts: Counter[str]
    length: int
    original_index: int


class LexicalIndex:
    """Reproducible BM25 index for a small document collection."""

    def __init__(self, documents: Sequence[Document]) -> None:
        indexed: list[_LexicalDocument] = []
        document_frequency: Counter[str] = Counter()
        for index, document in enumerate(documents):
            content_tokens = lexical_tokens(document.page_content)
            title_tokens = lexical_tokens(str(document.metadata.get("title") or ""))
            counts = Counter(content_tokens)
            for token, count in Counter(title_tokens).items():
                counts[token] += count * _TITLE_BOOST
            # Count each document containing a term once, regardless of its term frequency.
            document_frequency.update(counts.keys())
            indexed.append(
                _LexicalDocument(
                    document=document,
                    weighted_counts=counts,
                    length=max(1, len(content_tokens) + len(title_tokens)),
                    original_index=index,
                )
            )
        self._documents = tuple(indexed)
        self._document_frequency = document_frequency
        self._average_length = (
            sum(item.length for item in indexed) / len(indexed) if indexed else 1.0
        )

    def search(
        self,
        query: str,
        *,
        k: int,
        filter: dict[str, Any] | None = None,
    ) -> list[tuple[Document, float]]:
        """Return lexical matches in descending order of BM25 score."""

        if not isinstance(k, int) or isinstance(k, bool) or k < 0:
            raise ValueError("kには0以上の整数を指定してください")
        predicates = parse_filter(filter)
        query_terms = Counter(lexical_tokens(query))
        if k == 0 or not query_terms:
            return []
        total = len(self._documents)
        scored: list[tuple[_LexicalDocument, float]] = []
        for item in self._documents:
            if not metadata_matches(item.document.metadata, predicates):
                continue
            score = 0.0
            for token, query_count in query_terms.items():
                frequency = item.weighted_counts.get(token, 0.0)
                if frequency <= 0:
                    continue
                frequency_in_documents = self._document_frequency[token]
                inverse_frequency = math.log(
                    1.0
                    + (total - frequency_in_documents + 0.5)
                    / (frequency_in_documents + 0.5)
                )
                length_ratio = item.length / self._average_length
                denominator = frequency + _K1 * (1.0 - _B + _B * length_ratio)
                score += (
                    query_count
                    * inverse_frequency
                    * frequency
                    * (_K1 + 1.0)
                    / denominator
                )
            if score > 0 and math.isfinite(score):
                scored.append((item, score))
        scored.sort(key=lambda pair: (-pair[1], pair[0].original_index))
        return [(item.document, score) for item, score in scored[:k]]


__all__ = ["LexicalIndex", "lexical_tokens", "normalize_lexical_text"]
