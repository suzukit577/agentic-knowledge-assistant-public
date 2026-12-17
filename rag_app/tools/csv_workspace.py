"""登録済みのCSVを文書IDで選び、既存の計算処理へ渡す"""

from rag_app.tools.csv_core import CsvCoreMixin
from rag_app.tools.discovery_result import complete_discovery_result
from rag_app.tools.tabular_discovery import discover_tabular_documents
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentWorkspaceSnapshot,
)
from rag_app.workspace_file_support import verify_document_version

MAX_CSV_DOCUMENTS = 20


class CsvWorkspaceToolkit:
    """Snapshot内のCSVだけを一貫したID境界で扱う"""

    def __init__(
        self,
        snapshot: DocumentWorkspaceSnapshot,
        toolkit_type: type,
        vector_store=None,
    ):
        self.snapshot = snapshot
        self.vector_store = vector_store
        self._toolkit_type = toolkit_type
        self.records = tuple(
            sorted(
                (
                    document
                    for document in snapshot.documents
                    if document.extension == ".csv"
                    and DocumentCapability.TABLE_ANALYSIS in document.capabilities
                ),
                key=lambda document: (document.title.casefold(), document.document_id),
            )
        )
        self._records_by_id = {
            document.document_id: document for document in self.records
        }

    def discover_documents(self, query: str, limit: int) -> dict:
        """列名と先頭値を含む索引から関連CSVを探す"""

        if self.vector_store is None:
            raise ValueError("検索indexが設定されていません")
        return discover_tabular_documents(
            self.snapshot,
            self.vector_store,
            query=query,
            extensions={".csv"},
            limit=limit,
        )

    def list_documents(self, name_contains: str, limit: int) -> dict:
        """公開metadataだけを使ってCSV候補を列挙する"""

        if not 1 <= limit <= MAX_CSV_DOCUMENTS:
            raise ValueError(f"limitは1から{MAX_CSV_DOCUMENTS}の範囲で指定してください")
        query = name_contains.strip().casefold()
        matches = [
            document
            for document in self.records
            if not query or query in document.title.casefold()
        ]
        return complete_discovery_result(
            {
                "ok": True,
                "matched_count": len(matches),
                "documents": [
                    {
                        "document_id": document.document_id,
                        "title": document.title,
                        "collection": document.collection,
                        "role": document.role,
                    }
                    for document in matches[:limit]
                ],
                "truncated": len(matches) > limit,
            }
        )

    def toolkit(self, document_id: str) -> CsvCoreMixin:
        """IDをsnapshotのCSV recordにだけ解決する"""

        record = self._records_by_id.get(document_id)
        if record is None:
            raise ValueError(f"未知のdocument_idです: {document_id}")
        verify_document_version(record)
        return self._toolkit_type(record)
