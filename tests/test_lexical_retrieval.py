"""Test local lexical search for Japanese and identifiers."""

import unittest

from langchain_core.documents import Document

from rag_app.lexical_retrieval import LexicalIndex, lexical_tokens


class LexicalIndexTest(unittest.TestCase):
    def setUp(self) -> None:
        self.documents = [
            Document(
                page_content="利用者中心の行政サービスを設計する",
                metadata={"document_id": "doc_a", "title": "実践ガイド"},
            ),
            Document(
                page_content="標準ガイドラインの逐条解説",
                metadata={"document_id": "doc_b", "title": "DS-110"},
            ),
            Document(
                page_content="別の参考資料",
                metadata={"document_id": "doc_c", "title": "参考"},
            ),
        ]
        self.index = LexicalIndex(self.documents)

    def test_tokenizes_full_width_identifier_without_spaces(self) -> None:
        tokens = lexical_tokens("ＤＳ－１１０の逐条解説")

        self.assertIn("ds-110", tokens)
        self.assertIn("逐条", tokens)

    def test_title_identifier_and_japanese_text_affect_ranking(self) -> None:
        identifier = self.index.search("DS-110", k=2)
        japanese = self.index.search("利用者中心", k=2)

        self.assertEqual(identifier[0][0].metadata["document_id"], "doc_b")
        self.assertEqual(japanese[0][0].metadata["document_id"], "doc_a")

    def test_applies_same_metadata_filter_contract(self) -> None:
        results = self.index.search(
            "資料 ガイド",
            k=3,
            filter={"document_id": {"$in": ["doc_b", "doc_c"]}},
        )

        self.assertEqual(
            {document.metadata["document_id"] for document, _score in results},
            {"doc_b", "doc_c"},
        )


if __name__ == "__main__":
    unittest.main()
