"""Filter and group rows in ordinary worksheets."""

import pandas as pd
from openpyxl.utils import get_column_letter

from rag_app.tools.spreadsheet_models import SheetFilter
from rag_app.tools.spreadsheet_table import (
    MAX_RESULT_ROWS,
    _aggregate_frame,
    _compare_series,
    _selected_columns_have_formulas,
    _sheet_headers,
    _validate_columns,
)

# Apply the row limit before loading to keep web requests from expanding oversized tables.
MAX_TABLE_ROWS = 100_000


class SpreadsheetAnalysisMixin:
    """Apply only approved operations and reject arbitrary expressions."""

    def aggregate_sheet_table(
        self,
        workbook_id: str,
        sheet_id: str,
        header_row: int,
        filters: list[SheetFilter],
        group_by: list[str],
        value_column: str,
        operation: str,
        sort: str,
        limit: int,
        round_digits: int,
    ) -> dict:
        """Aggregate ordinary sheets using declarative filters and groups."""

        if not 1 <= header_row:
            raise ValueError("header_rowは1以上を指定してください")
        if not 0 <= limit <= MAX_RESULT_ROWS:
            raise ValueError(f"limitは0から{MAX_RESULT_ROWS}の範囲で指定してください")
        if not -1 <= round_digits <= 10:
            raise ValueError("round_digitsは-1から10の範囲で指定してください")

        record = self._record(workbook_id)
        with self._open_workbook(record, data_only=False) as formula_workbook:
            formula_sheet = self._sheet(formula_workbook, sheet_id)
            headers = _sheet_headers(formula_sheet, header_row)
            selected_columns = {
                *(condition.column for condition in filters),
                *group_by,
                *([value_column] if value_column else []),
            }
            _validate_columns(headers, selected_columns)
            if _selected_columns_have_formulas(
                formula_sheet,
                header_row,
                headers,
                selected_columns,
            ):
                raise ValueError("集計対象列に未対応の数式セルがあります")

        with self._open_workbook(record, data_only=True) as workbook:
            sheet = self._sheet(workbook, sheet_id)
            if sheet.max_row - header_row > MAX_TABLE_ROWS:
                raise ValueError(f"表が{MAX_TABLE_ROWS}行の上限を超えています")
            headers = _sheet_headers(sheet, header_row)
            selected = [header for header in headers if header in selected_columns]
            if not selected:
                # Use the first column to identify nonempty rows even for count(*).
                selected = [next(iter(headers))]
            rows = [
                [sheet.cell(row_index, headers[header]).value for header in selected]
                for row_index in range(header_row + 1, sheet.max_row + 1)
            ]
            frame = pd.DataFrame(rows, columns=selected).dropna(how="all")
            for condition in filters:
                frame = frame[
                    _compare_series(
                        frame[condition.column],
                        condition.operator,
                        condition.value,
                    )
                ]
            filtered_count = len(frame)
            result = _aggregate_frame(
                frame,
                group_by,
                value_column,
                operation,
                sort,
                limit,
                round_digits,
            )
            return {
                "ok": True,
                "workbook_id": record.workbook_id,
                "document_id": record.workbook_id,
                "title": record.title,
                "sheet_id": sheet_id,
                "sheet_name": sheet.title,
                "source_range": (
                    f"A{header_row}:"
                    f"{get_column_letter(max(headers.values()))}{sheet.max_row}"
                ),
                "filtered_row_count": filtered_count,
                "result": result,
            }
