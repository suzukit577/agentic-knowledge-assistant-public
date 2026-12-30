"""Test document boundaries, table identification and reranking by title and contents."""

import unittest

from langchain_core.documents import Document

from rag_app.document_loading import CHUNK_SIZE, split_document
from rag_app.hybrid_retrieval import HybridVectorStore
from rag_app.vector_store import NumpyVectorStore
from tests.test_vector_store import FakeEmbeddings


class StructureSearchTest(unittest.TestCase):
    def test_word_outline_does_not_mix_with_body_or_lose_headings(self):
        text = "表紙\n\n第１章 目的\t3\n\n第２章 対象\t4\n\n目的\n\n手続を定める\n\n対象\n\n申請者"
        doc = Document(
            page_content=text, metadata={"extension": ".docx", "document_id": "a"}
        )
        chunks = split_document(doc)
        self.assertEqual(
            [x.page_content for x in chunks],
            [
                "表紙",
                "第１章 目的\t3\n\n第２章 対象\t4",
                "目的\n\n手続を定める",
                "対象\n\n申請者",
            ],
        )
        self.assertEqual(
            [i for i, x in enumerate(chunks) if x.metadata.get("outline")], [1]
        )
        self.assertTrue(all(x.metadata["document_id"] == "a" for x in chunks))
        self.assertNotIn("outline", doc.metadata)

    def test_numeric_word_outline_is_distinct_from_ordinary_paragraphs(self):
        doc = Document(
            page_content="注意事項\n1.\t提出物\t1\n2.\t期限\t2\n提出物\n申請書",
            metadata={"extension": ".docx"},
        )
        chunks = split_document(doc)
        self.assertTrue(chunks[1].metadata["outline"])
        self.assertIn("提出物", chunks[-1].page_content)
        self.assertNotIn("注意事項", chunks[1].page_content)

    def test_sheet_context_is_repeated_without_splitting_ordinary_rows(self):
        header = "Workbook: items.xlsx\nSheet: 備品\n"
        rows = [f"備品{i} | {'.' * 70}" for i in range(90)]
        doc = Document(
            page_content=header + "\n".join(rows),
            metadata={"extension": ".xlsx", "sheet_name": "備品"},
        )
        chunks = split_document(doc)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(
            all(
                x.page_content.startswith(header)
                and len(x.page_content) <= CHUNK_SIZE
                and x.metadata["sheet_name"] == "備品"
                for x in chunks
            )
        )
        self.assertEqual(
            {r for x in chunks for r in x.page_content.splitlines()[2:]}, set(rows)
        )

    def test_csv_long_row_stays_bounded_and_preserves_tail(self):
        doc = Document(
            page_content="CSV: data.csv\n" + "x" * (2 * CHUNK_SIZE) + "終端",
            metadata={"extension": ".csv"},
        )
        chunks = split_document(doc)
        self.assertTrue(
            all(
                len(x.page_content) <= CHUNK_SIZE
                and x.page_content.startswith("CSV: data.csv\n")
                for x in chunks
            )
        )
        self.assertTrue(chunks[-1].page_content.endswith("終端"))

    def test_long_pages_split_at_chapter_and_markdown_headings(self):
        for ext, heading in [(".md", "## 追加"), (".pdf", "第２章 追加")]:
            with self.subTest(ext=ext):
                doc = Document(
                    page_content="前" * 1200 + "\n" + heading + "\n" + "後" * 1100,
                    metadata={"extension": ext, "page": 9},
                )
                chunks = split_document(doc)
                self.assertEqual(len(chunks), 2)
                self.assertTrue(chunks[1].page_content.startswith(heading))
                self.assertTrue(all(x.metadata["page"] == 9 for x in chunks))

    def store(self, query):
        docs = [
            Document(
                page_content="別冊", metadata={"title": "AB-42", "document_id": "other"}
            ),
            Document(
                page_content="注意",
                metadata={
                    "title": "申請手引テンプレート例.docx",
                    "document_id": "guide",
                },
            ),
            Document(
                page_content="項目",
                metadata={
                    "title": "申請手引テンプレート例.docx",
                    "document_id": "guide",
                    "outline": True,
                },
            ),
        ]
        return HybridVectorStore(
            NumpyVectorStore.build(
                docs,
                FakeEmbeddings(
                    {"別冊": [0.0], "注意": [1.0], "項目": [2.0], query: [0.0]}
                ),
            )
        )

    def test_outline_can_outrank_other_passages_but_not_bypass_filter(self):
        query = "申請手引の章立て"
        store = self.store(query)
        self.assertEqual(store.similarity_search(query, k=1)[0].page_content, "項目")
        self.assertEqual(
            store.similarity_search(query, k=1, filter={"document_id": "other"})[
                0
            ].page_content,
            "別冊",
        )

    def test_code_in_title_takes_priority_over_another_named_file(self):
        query = "AB-42で申請手引の目次を確認"
        self.assertEqual(
            self.store(query).similarity_search(query, k=1)[0].page_content, "別冊"
        )

    def test_outline_intent_can_match_a_partial_title(self):
        query = "申請に必要なものの章立て"
        self.assertEqual(
            self.store(query).similarity_search(query, k=1)[0].page_content, "項目"
        )

    def test_ordinary_query_preserves_order_within_named_file(self):
        query = "申請手引にある条件"
        self.assertEqual(
            self.store(query).similarity_search(query, k=1)[0].page_content, "注意"
        )
