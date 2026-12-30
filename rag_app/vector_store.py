"""Store documents as JSON Lines and vectors in NumPy format without pickle. This small local store provides only the similarity search required here and exposes no server."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStore
from numpy.typing import NDArray

from rag_app.vector_filters import (
    metadata_matches,
    parse_filter,
    reject_unknown_kwargs,
    validate_vectors,
)
from rag_app.vector_index_io import load_index, save_index

DEFAULT_BATCH_SIZE = 100


class NumpyVectorStore(VectorStore):
    """Read-oriented, in-memory vector store compatible with LangChain."""

    def __init__(
        self,
        embedding: Embeddings,
        documents: Sequence[Document],
        vectors: NDArray[np.float32],
    ) -> None:
        self._embedding = embedding
        self._documents = tuple(documents)
        self._vectors = validate_vectors(vectors, len(self._documents))

    @property
    def embeddings(self) -> Embeddings:
        """Return the embedding implementation used for queries."""

        return self._embedding

    @property
    def documents(self) -> tuple[Document, ...]:
        """Return read-only documents in the order of the validated index."""

        # Share the snapshot with lexical search to avoid a separate filesystem scan.
        return self._documents

    @classmethod
    def build(
        cls,
        documents: Sequence[Document],
        embedding: Embeddings,
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> NumpyVectorStore:
        """Embed documents in bounded batches and build the vector store."""

        documents = tuple(documents)
        if not documents:
            raise ValueError("Vector Storeの構築には1件以上の文書が必要です")
        if (
            not isinstance(batch_size, int)
            or isinstance(batch_size, bool)
            or batch_size <= 0
        ):
            raise ValueError("batch_sizeには1以上の整数を指定してください")

        batches: list[NDArray[np.float32]] = []
        dimension: int | None = None
        for start in range(0, len(documents), batch_size):
            batch = documents[start : start + batch_size]
            embedded = embedding.embed_documents(
                [document.page_content for document in batch]
            )
            vectors = np.asarray(embedded, dtype=np.float32)
            if vectors.ndim != 2 or vectors.shape[0] != len(batch):
                raise ValueError(
                    "Embeddingが文書数と一致する2次元ベクトルを返しませんでした"
                )
            if vectors.shape[1] == 0:
                raise ValueError("Embeddingの次元数は1以上である必要があります")
            if dimension is None:
                dimension = int(vectors.shape[1])
            elif vectors.shape[1] != dimension:
                raise ValueError("Embeddingの次元数がbatch間で一致しません")
            if not np.isfinite(vectors).all():
                raise ValueError("Embeddingに有限でない値が含まれています")
            batches.append(vectors)

        return cls(embedding, documents, np.concatenate(batches, axis=0))

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        embedding: Embeddings,
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
        **kwargs: Any,
    ) -> NumpyVectorStore:
        """Build the index in batches using the standard LangChain factory."""

        reject_unknown_kwargs(kwargs)
        return cls.build(documents, embedding, batch_size=batch_size)

    @classmethod
    def from_texts(
        cls,
        texts: list[str],
        embedding: Embeddings,
        metadatas: list[dict[str, Any]] | None = None,
        *,
        ids: list[str] | None = None,
        batch_size: int = DEFAULT_BATCH_SIZE,
        **kwargs: Any,
    ) -> NumpyVectorStore:
        """Create documents from strings and index them in batches."""

        reject_unknown_kwargs(kwargs)
        if metadatas is not None and len(metadatas) != len(texts):
            raise ValueError("metadatasの件数がtextsの件数と一致しません")
        if ids is not None and len(ids) != len(texts):
            raise ValueError("idsの件数がtextsの件数と一致しません")

        documents = [
            Document(
                page_content=text,
                metadata=metadatas[index] if metadatas is not None else {},
                id=ids[index] if ids is not None else None,
            )
            for index, text in enumerate(texts)
        ]
        return cls.build(documents, embedding, batch_size=batch_size)

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        *,
        filter: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[Document]:
        """Return documents in ascending order of squared L2 distance."""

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
        """Return documents with squared L2 distances. Smaller values indicate closer matches."""

        return self.semantic_similarity_search_with_score(
            query,
            k=k,
            filter=filter,
            **kwargs,
        )

    def semantic_similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        *,
        filter: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[tuple[Document, float]]:
        """Return a semantic-only ranking for comparison with hybrid search."""

        reject_unknown_kwargs(kwargs)
        if not isinstance(k, int) or isinstance(k, bool) or k < 0:
            raise ValueError("kには0以上の整数を指定してください")
        predicates = parse_filter(filter)
        candidate_indices = np.fromiter(
            (
                index
                for index, document in enumerate(self._documents)
                if metadata_matches(document.metadata, predicates)
            ),
            dtype=np.intp,
        )
        if k == 0 or candidate_indices.size == 0:
            return []

        query_vector = np.asarray(
            self._embedding.embed_query(query),
            dtype=np.float32,
        )
        if query_vector.ndim != 1:
            raise ValueError("Query Embeddingは1次元ベクトルである必要があります")
        if query_vector.shape[0] != self._vectors.shape[1]:
            raise ValueError("Query Embeddingとindexの次元数が一致しません")
        if not np.isfinite(query_vector).all():
            raise ValueError("Query Embeddingに有限でない値が含まれています")

        differences = self._vectors[candidate_indices] - query_vector
        distances = np.sum(differences * differences, axis=1)
        # Use a stable sort to preserve original document order for ties.
        nearest = np.argsort(distances, kind="stable")[:k]
        return [
            (
                self._documents[int(candidate_indices[position])],
                float(distances[position]),
            )
            for position in nearest
        ]

    def _select_relevance_score_fn(self):
        """Convert squared L2 distance to LangChain relevance on a scale from 0 to 1."""

        return lambda distance: 1.0 / (1.0 + distance)

    def save(self, directory: str | Path) -> None:
        """Save the index without pickle and commit the manifest last."""

        save_index(Path(directory), self._documents, self._vectors)

    @classmethod
    def load(
        cls,
        directory: str | Path,
        embedding: Embeddings,
    ) -> NumpyVectorStore:
        """Validate and load a saved index without calling the embedding API."""

        documents, vectors = load_index(Path(directory))
        return cls(embedding, documents, vectors)
