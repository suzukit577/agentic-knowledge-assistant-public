"""Inspect Excel workbooks in read-only mode. Accept only workbook and sheet IDs from the snapshot and keep local paths private. Filters, pivots and aggregates are deterministic for identical inputs."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager

import openpyxl

from rag_app.tools.discovery_result import complete_discovery_result
from rag_app.tools.spreadsheet_analysis import SpreadsheetAnalysisMixin
from rag_app.tools.spreadsheet_common import _normalize
from rag_app.tools.spreadsheet_factory import create_spreadsheet_tools
from rag_app.tools.spreadsheet_inspection import SpreadsheetInspectionMixin
from rag_app.tools.spreadsheet_models import (
    SheetFilter,
    WorkbookRecord,
)
from rag_app.tools.spreadsheet_pivot import (
    _deterministic_pivot_answer,
    _find_pivot_extreme_rows,
)
from rag_app.tools.spreadsheet_schedule_tool import SpreadsheetScheduleMixin
from rag_app.tools.tabular_discovery import discover_tabular_documents
from rag_app.workspace_models import DocumentCapability, DocumentWorkspaceSnapshot
from rag_app.workspace_file_support import verify_document_version

MAX_WORKBOOKS = 20
MAX_WORKSHEET_ROWS = 100_000
MAX_WORKSHEET_COLUMNS = 512


class SpreadsheetToolkit(
    SpreadsheetInspectionMixin,
    SpreadsheetAnalysisMixin,
    SpreadsheetScheduleMixin,
):
    """Open only Excel files from the snapshot in read-only mode."""

    def __init__(self, snapshot: DocumentWorkspaceSnapshot, vector_store=None) -> None:
        self.snapshot = snapshot
        self.vector_store = vector_store
        documents = sorted(
            (
                document
                for document in snapshot.documents
                if DocumentCapability.TABLE_ANALYSIS in document.capabilities
                and document.extension in {".xlsx", ".xlsm"}
            ),
            key=lambda document: _normalize(document.title),
        )
        self.records = [
            WorkbookRecord(
                workbook_id=document.document_id,
                path=document.local_path,
                title=document.title,
                collection=document.collection,
                role=document.role,
            )
            for document in documents
        ]
        self.records_by_id = {record.workbook_id: record for record in self.records}

    def discover_spreadsheets(self, query: str, limit: int) -> dict:
        """Find relevant workbooks by indexed sheet and column names."""

        if self.vector_store is None:
            raise ValueError("検索indexが設定されていません")
        return discover_tabular_documents(
            self.snapshot,
            self.vector_store,
            query=query,
            extensions={".xlsx", ".xlsm"},
            limit=limit,
        )

    def list_spreadsheets(self, name_contains: str, limit: int) -> dict:
        if not 1 <= limit <= MAX_WORKBOOKS:
            raise ValueError(f"limitは1から{MAX_WORKBOOKS}の範囲で指定してください")
        query = _normalize(name_contains).casefold().strip()
        matches = [
            record
            for record in self.records
            if not query or query in _normalize(record.title).casefold()
        ]
        return complete_discovery_result(
            {
                "ok": True,
                "matched_count": len(matches),
                "workbooks": [
                    {
                        "workbook_id": record.workbook_id,
                        "title": record.title,
                        "collection": record.collection,
                        "role": record.role,
                    }
                    for record in matches[:limit]
                ],
                "truncated": len(matches) > limit,
            }
        )

    def _record(self, workbook_id: str) -> WorkbookRecord:
        record = self.records_by_id.get(workbook_id)
        if record is None:
            raise ValueError(f"未知のworkbook_idです: {workbook_id}")
        verify_document_version(self.snapshot.resolve(workbook_id))
        return record

    @staticmethod
    def _sheet(workbook, sheet_id: str):
        match = re.fullmatch(r"sheet_(\d{3})", sheet_id)
        if match is None:
            raise ValueError(f"未知のsheet_idです: {sheet_id}")
        index = int(match.group(1)) - 1
        if index < 0 or index >= len(workbook.worksheets):
            raise ValueError(f"未知のsheet_idです: {sheet_id}")
        return workbook.worksheets[index]

    @contextmanager
    def _open_workbook(
        self,
        record: WorkbookRecord,
        *,
        data_only: bool,
    ) -> Iterator:
        try:
            # Check sheet dimensions in read-only mode before creating all cell objects.
            probe = openpyxl.load_workbook(
                record.path,
                data_only=data_only,
                read_only=True,
            )
            try:
                if any(
                    sheet.max_row > MAX_WORKSHEET_ROWS
                    or sheet.max_column > MAX_WORKSHEET_COLUMNS
                    for sheet in probe.worksheets
                ):
                    raise ValueError("workbookの行数または列数が上限を超えています")
            finally:
                probe.close()
            workbook = openpyxl.load_workbook(
                record.path,
                data_only=data_only,
                read_only=False,
            )
        # Report broken archives and decoding failures as tool errors so the agent loop can continue.
        except Exception as error:
            raise ValueError("workbookを読み取れません") from error
        try:
            yield workbook
        finally:
            workbook.close()


__all__ = [
    "SheetFilter",
    "SpreadsheetToolkit",
    "_deterministic_pivot_answer",
    "_find_pivot_extreme_rows",
    "create_spreadsheet_tools",
]
