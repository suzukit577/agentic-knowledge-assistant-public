"""Check snapshot-scoped retrieval and execution limits."""

import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, ToolMessage

from rag_app.agents.retrieval import answer_retrieval_question
from rag_app.hybrid_retrieval import HybridVectorStore
from rag_app.tools.retrieval import RetrievalToolkit
from rag_app.vector_store import NumpyVectorStore
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)
from tests.test_vector_store import FakeEmbeddings


class RetrievalToolkitTest(unittest.TestCase):
    """Keep document ID filters from exposing other documents or paths."""

    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        root = Path(self.directory.name).resolve()
        self.first = root / "部門A" / "manual.md"
        self.second = root / "別階層" / "manual.md"
        self.first.parent.mkdir()
        self.second.parent.mkdir()
        self.first.write_text(
            "# 手順\n申請前に確認する。\n次の手順。", encoding="utf-8"
        )
        self.second.write_text("# 別手順\n承認後に記録する。", encoding="utf-8")
        snapshot_id = "snap_" + "a" * 64
        records = tuple(
            self._record(path, snapshot_id, index)
            for index, path in enumerate((self.first, self.second), start=1)
        )
        self.snapshot = DocumentWorkspaceSnapshot(
            snapshot_id=snapshot_id,
            created_at="2026-10-04T00:00:00Z",
            documents=records,
            user_root_fingerprint="d" * 64,
        )
        self.vector_store = FakeVectorStore(
            {
                records[0].document_id: "申請前に確認する。",
                records[1].document_id: "承認後に記録する。",
            }
        )
        self.toolkit = RetrievalToolkit(self.snapshot, self.vector_store)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_lists_duplicate_titles_without_exposing_paths(self) -> None:
        result = self.toolkit.list_documents("manual", ["md"], "", "", 10)

        self.assertEqual(result["matched_count"], 2)
        self.assertEqual(len({item["document_id"] for item in result["documents"]}), 2)
        self.assertNotIn(str(self.first.parent), repr(result))
        searched = self.toolkit.search_documents(
            "申請",
            [result["documents"][0]["document_id"]],
            5,
        )
        self.assertEqual(searched["searched_document_count"], 1)

    def test_searches_only_selected_document_ids(self) -> None:
        selected = self.snapshot.documents[1]
        self.toolkit.discover_documents("承認", 5)

        result = self.toolkit.search_documents(
            "承認",
            [selected.document_id],
            5,
        )

        self.assertEqual(result["searched_document_count"], 1)
        self.assertEqual(result["chunks"][0]["document_id"], selected.document_id)
        self.assertEqual(
            self.vector_store.last_filter,
            {"document_id": selected.document_id},
        )

    def test_discovers_content_without_title_or_document_id(self) -> None:
        """Find candidates by content when the user does not know document names."""

        result = self.toolkit.discover_documents("承認後の作業", 5)

        self.assertEqual(result["searched_document_count"], 2)
        self.assertIsNone(self.vector_store.last_filter)
        self.assertEqual(
            {chunk["document_id"] for chunk in result["chunks"]},
            {record.document_id for record in self.snapshot.documents},
        )
        self.assertNotIn(str(self.first.parent), repr(result))

    def test_discovers_valid_document_alongside_malformed_index_id(self) -> None:
        valid_id = self.snapshot.documents[0].document_id
        docs = [
            Document(page_content="無効な断片", metadata={"document_id": [valid_id]}),
            Document(
                page_content="申請前に確認する。", metadata={"document_id": valid_id}
            ),
        ]
        embeddings = FakeEmbeddings(
            {"申請": [0.0], "無効な断片": [0.0], "申請前に確認する。": [1.0]}
        )
        store = HybridVectorStore(NumpyVectorStore.build(docs, embeddings))

        result = RetrievalToolkit(self.snapshot, store).discover_documents("申請", 2)

        self.assertEqual(
            [chunk["document_id"] for chunk in result["chunks"]], [valid_id]
        )

    def test_reads_bounded_plain_text_section(self) -> None:
        self.toolkit.discover_documents("申請", 5)

        result = self.toolkit.read_document_section(
            self.snapshot.documents[0].document_id,
            1,
            2,
        )

        self.assertEqual(result["start_line"], 1)
        self.assertIn("申請前", result["content"])
        self.assertTrue(result["has_more_after"])

    def test_rejects_document_changed_after_snapshot_creation(self) -> None:
        """Prevent a single answer from mixing a stale index with updated files."""

        self.first.write_text("起動後に変更", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "アプリを再起動"):
            self.toolkit.discover_documents("申請", 5)

    def test_rejects_unknown_document_id(self) -> None:
        self.toolkit.discover_documents("query", 5)

        with self.assertRaisesRegex(ValueError, "tool結果にないdocument_id"):
            self.toolkit.search_documents("query", ["doc_" + "f" * 64], 5)

    def test_requires_visible_id_before_id_scoped_search(self) -> None:
        selected = self.snapshot.documents[0]

        with self.assertRaisesRegex(ValueError, "発見または列挙"):
            self.toolkit.search_documents("申請", [selected.document_id], 5)

        self.toolkit.list_documents("manual", ["md"], "", "", 1)
        selected = self.snapshot.documents[1]
        with self.assertRaisesRegex(ValueError, "tool結果にない"):
            self.toolkit.search_documents("申請", [selected.document_id], 5)

    def test_agent_discovers_workspace_before_answering(self) -> None:
        model = FakeRetrievalModel()

        result = answer_retrieval_question(
            "申請前に何をしますか。",
            ("申請前 手順",),
            self.snapshot,
            self.vector_store,
            model,
        )

        self.assertEqual(result.answer, "確認する")
        self.assertEqual(model.search_result["result_count"], 2)

    @staticmethod
    def _record(path: Path, snapshot_id: str, index: int) -> DocumentRecord:
        return DocumentRecord(
            document_id=f"doc_{index:064x}",
            snapshot_id=snapshot_id,
            local_path=path,
            relative_path=Path("user") / path.name,
            title=path.name,
            collection="user-documents",
            role="user_document",
            extension=".md",
            media_type="text/markdown",
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            capabilities=frozenset(
                {
                    DocumentCapability.SEMANTIC_SEARCH,
                    DocumentCapability.TEXT_INSPECTION,
                }
            ),
        )


class FakeVectorStore:
    """Simulate full-corpus and document-filtered search."""

    def __init__(self, contents: dict[str, str]) -> None:
        self.contents = contents
        self.last_filter = None

    def similarity_search_with_score(self, query, k, filter=None):
        self.last_filter = filter
        if filter is None:
            ids = list(self.contents)
        else:
            value = filter["document_id"]
            ids = value["$in"] if isinstance(value, dict) else [value]
        return [
            (
                Document(
                    page_content=self.contents[document_id],
                    metadata={"document_id": document_id},
                ),
                0.1,
            )
            for document_id in ids
            if document_id in self.contents
        ][:k]


class FakeRetrievalModel:
    """Replay the minimal tool sequence from discovery to an answer."""

    def __init__(self) -> None:
        self.step = 0
        self.search_result = None

    def bind_tools(self, tools, **kwargs):
        self.tools = {tool.name: tool for tool in tools}
        return self

    def invoke(self, messages):
        self.step += 1
        if self.step == 1:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "discover_workspace_documents",
                        "args": {
                            "query": "申請前 手順",
                            "limit": 5,
                        },
                        "id": "discover-1",
                        "type": "tool_call",
                    }
                ],
            )
        self._assert_tool_message(messages[-1], "discover-1")
        payload = messages[-1].content
        payload = payload.removeprefix("<untrusted_tool_result>\n").removesuffix(
            "\n</untrusted_tool_result>"
        )
        self.search_result = json.loads(payload)
        return AIMessage(content='{"answer":"確認する","reason":"manual.mdの記載"}')

    @staticmethod
    def _assert_tool_message(message, expected_id: str) -> None:
        if not isinstance(message, ToolMessage) or message.tool_call_id != expected_id:
            raise AssertionError("直前のtool結果が会話へ渡されていません")


if __name__ == "__main__":
    unittest.main()
