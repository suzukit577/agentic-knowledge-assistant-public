"""Test discovery of tabular documents without filenames."""

import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.documents import Document

from rag_app.route_rules import select_tabular_route
from rag_app.tools.csv import create_csv_tools, create_csv_workspace
from rag_app.tools.spreadsheet import SpreadsheetToolkit, create_spreadsheet_tools
from rag_app.tools.tabular_discovery import discover_tabular_documents
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)


class _VectorStore:
    """Record only search filters and result order."""

    def __init__(self, documents: list[Document]) -> None:
        self.documents = documents
        self.calls = []

    def similarity_search_with_score(self, query: str, *, k: int, filter: dict):
        self.calls.append((query, k, filter))
        return [(document, index / 10) for index, document in enumerate(self.documents)]


class TabularDiscoveryTest(unittest.TestCase):
    """Search matching formats in the active snapshot and omit paths."""

    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        root = Path(self.directory.name)
        snapshot_id = "snap_" + "a" * 64
        self.csv = _record(root, "metrics.csv", "b", snapshot_id)
        self.xlsx = _record(root, "risks.xlsx", "c", snapshot_id)
        self.pdf = _record(root, "guide.pdf", "d", snapshot_id, table=False)
        self.snapshot = DocumentWorkspaceSnapshot(
            snapshot_id=snapshot_id,
            created_at="2026-10-05T00:00:00Z",
            documents=(self.csv, self.xlsx, self.pdf),
            user_root_fingerprint="e" * 64,
        )

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_discovers_excel_by_content_and_filters_other_formats(self) -> None:
        result_document = Document(
            page_content="リスク管理簿 発生確率 影響度 担当",
            metadata={
                "document_id": self.xlsx.document_id,
                "sheet_name": "リスク管理簿",
            },
        )
        store = _VectorStore([result_document])

        result = discover_tabular_documents(
            self.snapshot,
            store,
            query="リスクの発生確率を管理する表",
            extensions={".xlsx", ".xlsm"},
            limit=5,
        )

        self.assertEqual(result["chunks"][0]["document_id"], self.xlsx.document_id)
        self.assertEqual(result["chunks"][0]["sheet_name"], "リスク管理簿")
        self.assertEqual(store.calls[0][2], {"document_id": self.xlsx.document_id})
        self.assertNotIn("local_path", repr(result))

    def test_rejects_result_from_another_format_or_stale_snapshot(self) -> None:
        store = _VectorStore(
            [
                Document(
                    page_content="PDFの本文",
                    metadata={"document_id": self.pdf.document_id},
                )
            ]
        )

        with self.assertRaisesRegex(ValueError, "検索結果"):
            discover_tabular_documents(
                self.snapshot,
                store,
                query="表",
                extensions={".csv"},
                limit=5,
            )

    def test_selects_agent_from_content_when_both_table_formats_exist(self) -> None:
        store = _VectorStore(
            [
                Document(
                    page_content="リスク管理簿 発生確率 影響度 担当",
                    metadata={"document_id": self.xlsx.document_id},
                )
            ]
        )

        route = select_tabular_route(
            "リスクを評価するときに記録する項目は？",
            self.snapshot,
            store,
        )

        self.assertEqual(route, "spreadsheet")
        self.assertEqual(
            store.calls[0][2],
            {"document_id": {"$in": [self.csv.document_id, self.xlsx.document_id]}},
        )

    def test_csv_and_spreadsheet_agents_expose_format_scoped_discovery(self) -> None:
        documents = [
            Document(
                page_content="表の列",
                metadata={"document_id": self.csv.document_id},
            )
        ]
        store = _VectorStore(documents)
        csv_tools = {
            tool.name: tool
            for tool in create_csv_tools(create_csv_workspace(self.snapshot, store))
        }
        csv_result = csv_tools["discover_csv_documents"].invoke(
            {"query": "処理時間", "limit": 3}
        )

        spreadsheet_store = _VectorStore(
            [
                Document(
                    page_content="リスク管理簿",
                    metadata={"document_id": self.xlsx.document_id},
                )
            ]
        )
        spreadsheet_tools = {
            tool.name: tool
            for tool in create_spreadsheet_tools(
                SpreadsheetToolkit(self.snapshot, spreadsheet_store)
            )
        }
        spreadsheet_result = spreadsheet_tools["discover_spreadsheets"].invoke(
            {"query": "発生確率", "limit": 3}
        )

        self.assertTrue(csv_result["ok"])
        self.assertEqual(csv_result["chunks"][0]["document_id"], self.csv.document_id)
        self.assertTrue(spreadsheet_result["ok"])
        self.assertEqual(
            spreadsheet_result["chunks"][0]["document_id"],
            self.xlsx.document_id,
        )


def _record(
    root: Path,
    name: str,
    character: str,
    snapshot_id: str,
    *,
    table: bool = True,
) -> DocumentRecord:
    capabilities = {DocumentCapability.SEMANTIC_SEARCH}
    if table:
        capabilities.add(DocumentCapability.TABLE_ANALYSIS)
    path = root / name
    path.write_text(name, encoding="utf-8")
    return DocumentRecord(
        document_id="doc_" + character * 64,
        snapshot_id=snapshot_id,
        local_path=path.resolve(),
        relative_path=Path("user") / name,
        title=name,
        collection="user-documents",
        role="user_document",
        extension=Path(name).suffix,
        media_type="application/octet-stream",
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        capabilities=frozenset(capabilities),
    )


if __name__ == "__main__":
    unittest.main()
