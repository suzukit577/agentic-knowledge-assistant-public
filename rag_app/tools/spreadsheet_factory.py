"""Expose spreadsheet inspection to the model through tools with fixed inputs."""

from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.spreadsheet_models import (
    AggregateSheetInput,
    CalculateScheduleIntervalInput,
    FindPivotExtremeInput,
    InspectWorkbookInput,
    ListSpreadsheetsInput,
    SheetFilter,
    SheetInput,
)
from rag_app.tools.tabular_discovery import DiscoverTabularInput


def create_spreadsheet_tools(toolkit) -> list[BaseTool]:
    """Return strict-mode tools restricted to snapshot Excel files."""

    def result(callable_):
        try:
            return callable_()
        except (ValueError, KeyError, TypeError) as error:
            # Report only the error type needed to adjust arguments and omit exception text.
            return {
                "ok": False,
                "error": "tool execution failed",
                "error_type": type(error).__name__,
            }

    def list_spreadsheets(name_contains: str, limit: int) -> dict:
        return result(lambda: toolkit.list_spreadsheets(name_contains, limit))

    def discover_spreadsheets(query: str, limit: int) -> dict:
        """Find relevant workbooks by sheet names, columns and initial values without requiring file names."""

        return result(lambda: toolkit.discover_spreadsheets(query, limit))

    def inspect_workbook(workbook_id: str) -> dict:
        return result(lambda: toolkit.inspect_workbook(workbook_id))

    def get_sheet_filters(workbook_id: str, sheet_id: str) -> dict:
        return result(lambda: toolkit.get_sheet_filters(workbook_id, sheet_id))

    def find_pivot_extreme(
        workbook_id: str, sheet_id: str, value_field: str, direction: str
    ) -> dict:
        return result(
            lambda: toolkit.find_pivot_extreme(
                workbook_id, sheet_id, value_field, direction
            )
        )

    def aggregate_sheet_table(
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
        return result(
            lambda: toolkit.aggregate_sheet_table(
                workbook_id,
                sheet_id,
                header_row,
                filters,
                group_by,
                value_column,
                operation,
                sort,
                limit,
                round_digits,
            )
        )

    def calculate_schedule_interval(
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
        return result(
            lambda: toolkit.calculate_schedule_interval(
                workbook_id,
                sheet_id,
                header_row,
                start_event,
                start_occurrence,
                start_date_column,
                end_event,
                end_occurrence,
                end_date_column,
                counting,
            )
        )

    definitions = (
        (
            discover_spreadsheets,
            "discover_spreadsheets",
            "Excel内容の質問で最初に使い、関連chunkとworkbook IDを返す。",
            DiscoverTabularInput,
        ),
        (
            list_spreadsheets,
            "list_spreadsheets",
            "Workspace内のExcelを列挙し、opaque document IDを返す。",
            ListSpreadsheetsInput,
        ),
        (
            inspect_workbook,
            "inspect_workbook",
            "選択workbookのsheet、filter、Pivot、header候補を返す。",
            InspectWorkbookInput,
        ),
        (
            get_sheet_filters,
            "get_sheet_filters",
            "指定sheetでactiveな標準auto filter条件を返す。",
            SheetInput,
        ),
        (
            find_pivot_extreme,
            "find_pivot_extreme",
            "Pivot値fieldの極値と階層化された抽出条件を返す。",
            FindPivotExtremeInput,
        ),
        (
            aggregate_sheet_table,
            "aggregate_sheet_table",
            "通常表へ宣言的なfilter、group、集計を適用する。",
            AggregateSheetInput,
        ),
        (
            calculate_schedule_interval,
            "calculate_schedule_interval",
            "計画表の2イベント間の暦日数をsource付きで計算する。",
            CalculateScheduleIntervalInput,
        ),
    )
    return [
        StructuredTool.from_function(
            func=func, name=name, description=description, args_schema=schema
        )
        for func, name, description, schema in definitions
    ]
