"""Test semantic and lexical rank fusion and candidate constraints."""

import unittest

from langchain_core.documents import Document

from rag_app.hybrid_retrieval import HybridVectorStore, _fuse_rankings
from rag_app.vector_store import NumpyVectorStore
from tests.test_vector_store import FakeEmbeddings


class HybridVectorStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.documents = [
            Document(
                page_content="一般的な説明",
                metadata={"document_id": "doc_a", "title": "DS-100", "page": 1},
            ),
            Document(
                page_content="逐条解説",
                metadata={"document_id": "doc_b", "title": "DS-110", "page": 2},
            ),
            Document(
                page_content="逐条解説",
                metadata={"document_id": "doc_b", "title": "DS-110", "page": 2},
            ),
            Document(
                page_content="実践ガイド",
                metadata={"document_id": "doc_c", "title": "DS-120", "page": 3},
            ),
        ]
        embeddings = FakeEmbeddings(
            {
                "一般的な説明": [0.0, 0.0],
                "逐条解説": [1.0, 0.0],
                "実践ガイド": [2.0, 0.0],
                "DS-110": [0.0, 0.0],
                "逐条解説の方針": [0.0, 0.0],
                "ＤＳ－１２０の逐条解説": [0.0, 0.0],
                "DS-1100の逐条解説": [0.0, 0.0],
                "比較 DS-110 DS-120": [0.0, 0.0],
            }
        )
        self.embeddings = embeddings
        dense = NumpyVectorStore.build(self.documents, embeddings)
        self.store = HybridVectorStore(dense)

    def test_keeps_semantic_baseline_and_promotes_lexical_match(self) -> None:
        comparison = self.store.compare_rankings("DS-110", k=3)

        self.assertEqual(comparison.semantic[0][0].metadata["document_id"], "doc_a")
        self.assertEqual(comparison.lexical[0][0].metadata["document_id"], "doc_b")
        self.assertEqual(comparison.fused[0].document.metadata["document_id"], "doc_b")
        self.assertEqual(comparison.fused[0].lexical_rank, 1)
        self.assertEqual(self.embeddings.query_calls, ["DS-110"])

    def test_deduplicates_same_chunk_and_applies_filter(self) -> None:
        results = self.store.similarity_search_with_score(
            "DS-110",
            k=3,
            filter={"document_id": "doc_b"},
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0].metadata["document_id"], "doc_b")

    def test_keeps_first_semantic_hit_for_a_query_without_a_document_code(self) -> None:
        results = self.store.similarity_search_with_score("逐条解説の方針", k=3)
        self.assertEqual(
            [doc.metadata["document_id"] for doc, _ in results],
            ["doc_a", "doc_b", "doc_c"],
        )
        self.assertEqual([distance for _, distance in results], [1.0, 2.0, 3.0])

    def test_full_width_query_code_matches_ascii_title_before_body_overlap(
        self,
    ) -> None:
        results = self.store.similarity_search("ＤＳ－１２０の逐条解説", k=1)
        self.assertEqual(results[0].metadata["document_id"], "doc_c")

    def test_partial_code_cannot_override_the_first_semantic_hit(self) -> None:
        results = self.store.similarity_search("DS-1100の逐条解説", k=1)
        self.assertEqual(results[0].metadata["document_id"], "doc_a")

    def test_title_match_cannot_bypass_document_filter(self) -> None:
        results = self.store.similarity_search(
            "ＤＳ－１２０の逐条解説", k=3, filter={"document_id": "doc_b"}
        )
        self.assertEqual([doc.metadata["document_id"] for doc in results], ["doc_b"])

    def test_empty_query_does_not_call_embedding(self) -> None:
        self.assertEqual(self.store.similarity_search("　", k=3), [])
        self.assertEqual(self.embeddings.query_calls, [])

    def test_multi_document_query_keeps_more_than_one_document(self) -> None:
        results = self.store.similarity_search("比較 DS-110 DS-120", k=3)

        self.assertGreaterEqual(
            len({document.metadata["document_id"] for document in results}),
            2,
        )

    def test_repeated_chunks_leave_room_for_a_missing_semantic_document(self) -> None:
        docs = [
            Document(page_content=text, metadata={"document_id": doc_id})
            for text, doc_id in [
                ("手続の概要", "form"),
                ("対象者の要件", "guide"),
                ("申請の様式", "guide"),
                ("申請の様式と注意事項", "guide"),
            ]
        ]
        embeddings = FakeEmbeddings(
            {
                "申請の様式": [0.0],
                "申請の様式と注意事項": [1.0],
                "手続の概要": [2.0],
                "対象者の要件": [3.0],
                "申請の様式を知りたい": [2.9],
            }
        )
        store = HybridVectorStore(NumpyVectorStore.build(docs, embeddings))
        comparison = store.compare_rankings("申請の様式を知りたい", k=2)
        self.assertEqual(
            [item.document.metadata["document_id"] for item in comparison.fused],
            ["guide", "form"],
        )

    def test_top_semantic_hit_outranks_weak_overlap(self) -> None:
        semantic = [
            (Document(page_content=f"意味検索 {i}"), float(i)) for i in range(8)
        ]
        lexical = [
            (Document(page_content=f"語彙検索 {i}"), float(7 - i)) for i in range(7)
        ]
        # Only the eighth-ranked chunk appears in both rankings.
        lexical.append((semantic[-1][0], 0.5))

        fused = _fuse_rankings(semantic, lexical)

        self.assertIs(fused[0].document, semantic[0][0])
        self.assertIs(fused[1].document, lexical[0][0])
        self.assertEqual(len(fused), 15)

    def test_lexical_only_candidate_can_beat_low_rank_semantic_candidates(self) -> None:
        semantic = [
            (
                Document(
                    page_content=f"semantic {index}",
                    metadata={"document_id": f"doc_semantic_{index}"},
                ),
                float(index),
            )
            for index in range(1, 51)
        ]
        lexical_only = Document(
            page_content="PJMO exact identifier",
            metadata={"document_id": "doc_lexical_only"},
        )

        fused = _fuse_rankings(semantic, [(lexical_only, 10.0)])
        lexical_rank = next(
            index
            for index, candidate in enumerate(fused, start=1)
            if candidate.document is lexical_only
        )

        self.assertLessEqual(lexical_rank, 10)


if __name__ == "__main__":
    unittest.main()
