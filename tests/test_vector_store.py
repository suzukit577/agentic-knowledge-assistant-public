"""Test vector search, filtering, storage and corruption detection for NumPy indexes."""

import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from rag_app.vector_store import NumpyVectorStore


class FakeEmbeddings(Embeddings):
    def __init__(self, values: dict[str, list[float]]) -> None:
        self.values = values
        self.document_batches: list[list[str]] = []
        self.query_calls: list[str] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.document_batches.append(texts)
        return [self.values[text] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.query_calls.append(text)
        return self.values[text]


class EmbeddingsThatMustNotBeCalled(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise AssertionError(f"embed_documents was called: {texts}")

    def embed_query(self, text: str) -> list[float]:
        raise AssertionError(f"embed_query was called: {text}")


class NumpyVectorStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.embeddings = FakeEmbeddings(
            {
                "first": [0.0, 0.0],
                "second": [2.0, 0.0],
                "third": [0.0, 2.0],
                "fourth": [3.0, 3.0],
                "query": [1.0, 0.0],
            }
        )
        self.documents = [
            Document(
                id="doc-1",
                page_content="first",
                metadata={"source": "a", "kind": "note"},
            ),
            Document(
                id="doc-2",
                page_content="second",
                metadata={"source": "b", "kind": "note"},
            ),
            Document(
                id="doc-3",
                page_content="third",
                metadata={"source": "c", "kind": "sheet"},
            ),
            Document(
                id="doc-4",
                page_content="fourth",
                metadata={"source": "d", "kind": "sheet"},
            ),
        ]

    def test_builds_embeddings_in_batches_and_keeps_tie_order(self) -> None:
        store = NumpyVectorStore.from_documents(
            self.documents,
            self.embeddings,
            batch_size=2,
        )

        results = store.similarity_search_with_score("query", k=3)

        self.assertEqual(
            self.embeddings.document_batches,
            [["first", "second"], ["third", "fourth"]],
        )
        self.assertEqual(
            [document.page_content for document, _score in results],
            ["first", "second", "third"],
        )
        self.assertEqual([score for _document, score in results], [1.0, 1.0, 5.0])

    def test_exposes_immutable_documents_and_semantic_baseline(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)

        results = store.semantic_similarity_search_with_score("query", k=2)

        self.assertIsInstance(store.documents, tuple)
        self.assertEqual(store.documents, tuple(self.documents))
        self.assertEqual(
            [document.page_content for document, _score in results],
            ["first", "second"],
        )

    def test_filters_by_scalar_and_in_operator(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)

        scalar = store.similarity_search(
            "query",
            k=4,
            filter={"kind": "sheet"},
        )
        included = store.similarity_search(
            "query",
            k=4,
            filter={"source": {"$in": ["b", "d"]}},
        )

        self.assertEqual(
            [document.page_content for document in scalar],
            ["third", "fourth"],
        )
        self.assertEqual(
            [document.page_content for document in included],
            ["second", "fourth"],
        )

    def test_rejects_unknown_filter_operator(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)

        with self.assertRaisesRegex(ValueError, "使える演算子"):
            store.similarity_search(
                "query",
                filter={"source": {"$ne": "a"}},
            )

    def test_round_trip_uses_non_pickle_float32_vectors(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)
        with TemporaryDirectory() as directory:
            store.save(directory)

            vectors = np.load(Path(directory) / "vectors.npy", allow_pickle=False)
            loaded = NumpyVectorStore.load(directory, EmbeddingsThatMustNotBeCalled())

            self.assertEqual(vectors.dtype, np.dtype(np.float32))
            self.assertEqual(vectors.shape, (4, 2))
            self.assertEqual(
                [document.model_dump() for document in loaded._documents],
                [document.model_dump() for document in self.documents],
            )

    def test_rejects_corrupt_vector_file(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)
        with TemporaryDirectory() as directory:
            store.save(directory)
            directory_path = Path(directory)
            vectors_path = directory_path / "vectors.npy"
            vectors_path.write_bytes(b"not a numpy file")
            # Reject invalid NumPy files even when checksums match.
            manifest_path = directory_path / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["vectors_sha256"] = hashlib.sha256(
                vectors_path.read_bytes()
            ).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "安全に読み込めません"):
                NumpyVectorStore.load(directory, self.embeddings)

    def test_rejects_version_mismatch(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)
        with TemporaryDirectory() as directory:
            store.save(directory)
            manifest_path = Path(directory) / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["version"] += 1
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "version"):
                NumpyVectorStore.load(directory, self.embeddings)

    def test_rejects_inconsistent_manifest_shape(self) -> None:
        store = NumpyVectorStore.build(self.documents, self.embeddings)
        with TemporaryDirectory() as directory:
            store.save(directory)
            manifest_path = Path(directory) / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["count"] += 1
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "shape/count/dimension"):
                NumpyVectorStore.load(directory, self.embeddings)


if __name__ == "__main__":
    unittest.main()
