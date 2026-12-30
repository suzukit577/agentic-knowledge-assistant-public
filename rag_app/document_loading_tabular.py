"""Build bounded CSV and Excel profiles for selecting search candidates."""

from __future__ import annotations

import csv

import openpyxl
from langchain_core.documents import Document

from rag_app.workspace_models import DocumentRecord

MAX_PROFILE_ROWS = 50
MAX_PROFILE_COLUMNS = 40
MAX_CELL_CHARS = 200
MAX_PROFILE_CHARS = 20_000


def load_csv_profile(record: DocumentRecord) -> list[Document]:
    """Build a search profile from CSV columns and initial rows independently of full-data aggregates."""

    lines: list[str] = [f"CSV: {record.title}"]
    with record.local_path.open(encoding="utf-8", newline="") as source:
        reader = csv.reader(source)
        for row_number, row in enumerate(reader, start=1):
            if row_number > MAX_PROFILE_ROWS:
                break
            _append_line(lines, row[:MAX_PROFILE_COLUMNS])
            if _profile_length(lines) >= MAX_PROFILE_CHARS:
                break
    return [Document(page_content=_bounded_text(lines))]


def load_spreadsheet_profiles(record: DocumentRecord) -> list[Document]:
    """Index sheet titles, columns and initial values without executing workbook content."""

    workbook = openpyxl.load_workbook(
        record.local_path,
        read_only=True,
        data_only=True,
        keep_links=False,
    )
    try:
        documents = []
        for sheet in workbook.worksheets:
            lines = [f"Workbook: {record.title}", f"Sheet: {sheet.title}"]
            for row in sheet.iter_rows(
                min_row=1,
                max_row=min(sheet.max_row, MAX_PROFILE_ROWS),
                max_col=min(sheet.max_column, MAX_PROFILE_COLUMNS),
                values_only=True,
            ):
                _append_line(lines, row)
                if _profile_length(lines) >= MAX_PROFILE_CHARS:
                    break
            documents.append(
                Document(
                    page_content=_bounded_text(lines),
                    metadata={"sheet_name": sheet.title},
                )
            )
        return documents
    finally:
        workbook.close()


def _append_line(lines: list[str], values) -> None:
    """Skip empty cells and cap individual values to keep one cell from consuming the profile."""

    visible = [_cell_text(value) for value in values]
    line = " | ".join(value for value in visible if value)
    if line:
        lines.append(line)


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())[:MAX_CELL_CHARS]


def _bounded_text(lines: list[str]) -> str:
    return "\n".join(lines)[:MAX_PROFILE_CHARS]


def _profile_length(lines: list[str]) -> int:
    return sum(len(line) + 1 for line in lines)


__all__ = ["load_csv_profile", "load_spreadsheet_profiles"]
