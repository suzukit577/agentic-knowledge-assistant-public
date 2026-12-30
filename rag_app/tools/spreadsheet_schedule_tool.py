"""Compute the interval between two scheduled dates with source references."""

from rag_app.tools.spreadsheet_schedule import (
    _schedule_event_result,
    _select_schedule_event,
)
from rag_app.tools.spreadsheet_table import (
    _selected_columns_have_formulas,
    _sheet_headers,
    _validate_columns,
)

MAX_EVENT_COLUMNS = 50
# Apply the same size cap as ordinary aggregation to keep load limits consistent.
MAX_TABLE_ROWS = 100_000


class SpreadsheetScheduleMixin:
    """Apply selection rules and count calendar days deterministically outside the model."""

    def calculate_schedule_interval(
        self,
        workbook_id: str,
        sheet_id: str,
        header_row: int,
        start_event: str,
        start_occurrence: str,
        start_date_column: str,
        end_event: str,
        end_occurrence: str,
        end_date_column: str,
        counting: str,
    ) -> dict:
        """Select two scheduled events and calculate their calendar-day difference deterministically."""

        if not 1 <= header_row:
            raise ValueError("header_rowは1以上を指定してください")
        if not start_event.strip() or not end_event.strip():
            raise ValueError("開始・終了イベントを空にはできません")
        if start_occurrence not in {"first", "last", "unique"}:
            raise ValueError("start_occurrenceが未対応です")
        if end_occurrence not in {"first", "last", "unique"}:
            raise ValueError("end_occurrenceが未対応です")
        if counting not in {"inclusive", "exclusive"}:
            raise ValueError("countingはinclusiveまたはexclusiveを指定してください")

        record = self._record(workbook_id)
        with self._open_workbook(record, data_only=False) as formula_workbook:
            formula_sheet = self._sheet(formula_workbook, sheet_id)
            headers = _sheet_headers(formula_sheet, header_row)
            _validate_columns(headers, {start_date_column, end_date_column})
            event_columns = [
                column
                for column in headers
                if column not in {start_date_column, end_date_column}
            ]
            if not 1 <= len(event_columns) <= MAX_EVENT_COLUMNS:
                raise ValueError("イベント検索列を安全な上限内で取得できません")
            selected_columns = {
                *event_columns,
                start_date_column,
                end_date_column,
            }
            if _selected_columns_have_formulas(
                formula_sheet,
                header_row,
                headers,
                selected_columns,
            ):
                raise ValueError("イベント・日付列に未対応の数式セルがあります")

        with self._open_workbook(record, data_only=True) as workbook:
            sheet = self._sheet(workbook, sheet_id)
            if sheet.max_row - header_row > MAX_TABLE_ROWS:
                raise ValueError(f"表が{MAX_TABLE_ROWS}行の上限を超えています")
            headers = _sheet_headers(sheet, header_row)
            start = _select_schedule_event(
                sheet,
                headers,
                header_row,
                event_columns,
                start_event,
                start_occurrence,
                start_date_column,
            )
            end = _select_schedule_event(
                sheet,
                headers,
                header_row,
                event_columns,
                end_event,
                end_occurrence,
                end_date_column,
            )

        if end["date_value"] < start["date_value"]:
            raise ValueError("終了イベントの日付が開始イベントより前です")
        day_count = (end["date_value"] - start["date_value"]).days
        if counting == "inclusive":
            day_count += 1
        start_result = _schedule_event_result(
            "start",
            start_event,
            start,
            record,
            sheet.title,
        )
        end_result = _schedule_event_result(
            "end",
            end_event,
            end,
            record,
            sheet.title,
        )
        answer = f"{day_count}日"
        return {
            "ok": True,
            "operation": "schedule_interval",
            "workbook_id": record.workbook_id,
            "document_id": record.workbook_id,
            "title": record.title,
            "sheet_id": sheet_id,
            "sheet_name": sheet.title,
            "events": [start_result, end_result],
            "start_date": start_result["date"],
            "end_date": end_result["date"],
            "counting": counting,
            "day_count": day_count,
            "calculation": (
                f"{start_result['date']}から{end_result['date']}まで"
                f"{'両端を含めて' if counting == 'inclusive' else '日付差として'}"
                f"{day_count}日"
            ),
            "answer": answer,
            "answer_is_deterministic": True,
        }
