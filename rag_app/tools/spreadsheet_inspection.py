"""Inspect workbook structure, filters and pivot tables."""

from openpyxl.utils import get_column_letter, range_boundaries

from rag_app.tools.spreadsheet_common import _json_value, _normalize
from rag_app.tools.spreadsheet_pivot import (
    _deterministic_pivot_answer,
    _deterministic_pivot_condition_answer,
    _find_pivot_extreme_rows,
    _pivot_metadata,
    _pivot_row_fields,
)
from rag_app.tools.spreadsheet_table import _has_formulas, _header_candidates


class SpreadsheetInspectionMixin:
    """Expose only workbook structure while preserving the source file."""

    def inspect_workbook(self, workbook_id: str) -> dict:
        record = self._record(workbook_id)
        with self._open_workbook(record, data_only=False) as workbook:
            sheets = []
            for index, sheet in enumerate(workbook.worksheets, start=1):
                sheet_id = f"sheet_{index:03d}"
                # openpyxl 3.1 has no public API for the collection of pivot definitions.
                # Read stored values only. Never use this path to recalculate or update a workbook.
                pivots = [
                    _pivot_metadata(pivot) for pivot in getattr(sheet, "_pivots", [])
                ]
                sheets.append(
                    {
                        "sheet_id": sheet_id,
                        "sheet_name": sheet.title,
                        "state": sheet.sheet_state,
                        "used_range": sheet.calculate_dimension(),
                        "max_row": sheet.max_row,
                        "max_column": sheet.max_column,
                        "auto_filter_range": sheet.auto_filter.ref,
                        "table_count": len(sheet.tables),
                        "pivot_count": len(pivots),
                        "pivots": pivots,
                        "merged_cell_count": len(sheet.merged_cells.ranges),
                        "has_formulas": _has_formulas(sheet),
                        "header_candidates": _header_candidates(sheet),
                    }
                )
        return {
            "ok": True,
            "workbook_id": record.workbook_id,
            "document_id": record.workbook_id,
            "title": record.title,
            "sheet_count": len(sheets),
            "sheets": sheets,
        }

    def get_sheet_filters(self, workbook_id: str, sheet_id: str) -> dict:
        record = self._record(workbook_id)
        with self._open_workbook(record, data_only=False) as workbook:
            sheet = self._sheet(workbook, sheet_id)
            auto_filter = sheet.auto_filter
            if not auto_filter.ref:
                raise ValueError("指定sheetにauto filterがありません")
            min_col, min_row, _, _ = range_boundaries(auto_filter.ref)
            conditions = []
            for filter_column in auto_filter.filterColumn:
                filters = filter_column.filters
                unsupported = any(
                    getattr(filter_column, name, None) is not None
                    for name in (
                        "customFilters",
                        "dynamicFilter",
                        "colorFilter",
                        "iconFilter",
                        "top10",
                    )
                )
                if filters is None or unsupported:
                    raise ValueError("このauto filter条件には未対応です")
                column_index = min_col + filter_column.colId
                header = sheet.cell(min_row, column_index).value
                if header is None:
                    raise ValueError("auto filterのheaderを特定できません")
                values = [_json_value(value) for value in filters.filter]
                if filters.blank:
                    values.append(None)
                if not values:
                    raise ValueError("auto filterの条件値を取得できません")
                conditions.append(
                    {
                        "column": str(header),
                        "values": values,
                        "header_cell": (f"{get_column_letter(column_index)}{min_row}"),
                    }
                )
            if not conditions:
                raise ValueError("activeなauto filter条件がありません")
            return {
                "ok": True,
                "workbook_id": record.workbook_id,
                "document_id": record.workbook_id,
                "title": record.title,
                "sheet_id": sheet_id,
                "sheet_name": sheet.title,
                "filter_range": auto_filter.ref,
                "conditions": conditions,
            }

    def find_pivot_extreme(
        self,
        workbook_id: str,
        sheet_id: str,
        value_field: str,
        direction: str,
    ) -> dict:
        if direction not in {"max", "min"}:
            raise ValueError("directionはmaxまたはminを指定してください")
        record = self._record(workbook_id)
        with self._open_workbook(record, data_only=True) as workbook:
            sheet = self._sheet(workbook, sheet_id)
            matching = []
            for pivot in getattr(sheet, "_pivots", []):
                fields = [
                    str(field.name)
                    for field in (pivot.dataFields or [])
                    if getattr(field, "name", None)
                ]
                if any(
                    _normalize(field) == _normalize(value_field) for field in fields
                ):
                    matching.append(pivot)
            if len(matching) != 1:
                raise ValueError("値fieldに対応するPivotTableを一意に特定できません")

            pivot = matching[0]
            row_fields = _pivot_row_fields(pivot)
            if not row_fields:
                raise ValueError("PivotTableの行fieldを取得できません")
            matches = _find_pivot_extreme_rows(
                sheet,
                pivot.location.ref,
                pivot.location.firstDataCol,
                row_fields,
                value_field,
                direction,
            )
            result = {
                "ok": True,
                "workbook_id": record.workbook_id,
                "document_id": record.workbook_id,
                "title": record.title,
                "sheet_id": sheet_id,
                "sheet_name": sheet.title,
                "pivot_range": pivot.location.ref,
                "value_field": value_field,
                "direction": direction,
                "matches": matches,
            }
            answer = _deterministic_pivot_answer(matches, value_field)
            if answer is not None:
                result["answer"] = answer
                result["condition_answer"] = _deterministic_pivot_condition_answer(
                    matches
                )
                result["answer_is_deterministic"] = True
            return result
