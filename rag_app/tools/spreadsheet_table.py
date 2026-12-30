"""Detect headers, apply filters and group rows in ordinary sheets."""

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd
from openpyxl.utils import get_column_letter, range_boundaries

from rag_app.tools.spreadsheet_common import _json_value

MAX_HEADER_COLUMNS = 50
MAX_RESULT_ROWS = 100


def _header_candidates(sheet) -> list[dict]:
    row_candidates: set[int] = set()
    if sheet.auto_filter.ref:
        _, row, _, _ = range_boundaries(sheet.auto_filter.ref)
        row_candidates.add(row)
    for table in sheet.tables.values():
        _, row, _, _ = range_boundaries(table.ref)
        row_candidates.add(row)
    for pivot in getattr(sheet, "_pivots", []):
        _, row, _, _ = range_boundaries(pivot.location.ref)
        row_candidates.add(row)

    # For ordinary sheets without structural metadata, consider only the first nonempty row as a header.
    if not row_candidates:
        for row_index in range(1, min(sheet.max_row, 20) + 1):
            nonempty = sum(
                sheet.cell(row_index, column).value is not None
                for column in range(
                    1,
                    min(sheet.max_column, MAX_HEADER_COLUMNS) + 1,
                )
            )
            if nonempty >= 2:
                row_candidates.add(row_index)
                break

    candidates = []
    for row_index in sorted(row_candidates):
        values = [
            sheet.cell(row_index, column).value
            for column in range(1, min(sheet.max_column, MAX_HEADER_COLUMNS) + 1)
        ]
        named = [
            {"column": get_column_letter(index), "name": str(value)}
            for index, value in enumerate(values, start=1)
            if value is not None and str(value).strip()
        ]
        if len(named) >= 2:
            candidates.append({"row": row_index, "columns": named})
    return candidates


def _has_formulas(sheet) -> bool:
    return any(cell.data_type == "f" for row in sheet.iter_rows() for cell in row)


def _sheet_headers(sheet, header_row: int) -> dict[str, int]:
    if header_row > sheet.max_row:
        raise ValueError("header_rowがsheetの範囲外です")
    headers: dict[str, int] = {}
    for column in range(1, sheet.max_column + 1):
        value = sheet.cell(header_row, column).value
        if value is None or not str(value).strip():
            continue
        name = str(value)
        if name in headers:
            raise ValueError(f"headerが重複しています: {name}")
        headers[name] = column
    if not headers:
        raise ValueError("headerを取得できません")
    return headers


def _validate_columns(headers: dict[str, int], columns: set[str]) -> None:
    missing = columns - headers.keys()
    if missing:
        raise ValueError(f"存在しない列です: {sorted(missing)}")


def _selected_columns_have_formulas(
    sheet,
    header_row: int,
    headers: dict[str, int],
    selected_columns: set[str],
) -> bool:
    return any(
        sheet.cell(row, headers[column]).data_type == "f"
        for column in selected_columns
        for row in range(header_row + 1, sheet.max_row + 1)
    )


def _compare_series(series, operator: str, value):
    operations = {
        "eq": lambda: series == value,
        "ne": lambda: series != value,
        "gt": lambda: series > value,
        "gte": lambda: series >= value,
        "lt": lambda: series < value,
        "lte": lambda: series <= value,
    }
    try:
        return operations[operator]()
    except (KeyError, TypeError) as error:
        raise ValueError("filterの列型と値が一致しません") from error


def _aggregate_frame(
    frame: pd.DataFrame,
    group_by: list[str],
    value_column: str,
    operation: str,
    sort: str,
    limit: int,
    round_digits: int,
):
    if operation not in {"mean", "sum", "min", "max", "count"}:
        raise ValueError("未対応の集計方法です")
    if sort not in {"none", "value_asc", "value_desc"}:
        raise ValueError("未対応の並び順です")
    if operation != "count" and not value_column:
        raise ValueError("count以外ではvalue_columnが必要です")
    if operation != "count":
        numeric = pd.to_numeric(frame[value_column], errors="coerce")
        if numeric.notna().sum() != frame[value_column].notna().sum():
            raise ValueError("value_columnに数値でない値があります")
        frame = frame.assign(**{value_column: numeric})

    if group_by:
        grouped = frame.groupby(group_by, dropna=False)
        values = (
            grouped.size()
            if operation == "count"
            else getattr(grouped[value_column], operation)()
        )
        result_frame = values.rename("value").reset_index()
        if sort != "none":
            result_frame = result_frame.sort_values(
                "value",
                ascending=sort == "value_asc",
                kind="stable",
            )
        if limit:
            result_frame = result_frame.head(limit)
        if len(result_frame) > MAX_RESULT_ROWS:
            raise ValueError(f"group結果が{MAX_RESULT_ROWS}件を超えています")
        return [
            {
                **{column: _json_value(row[column]) for column in group_by},
                "value": _rounded_value(row["value"], round_digits),
            }
            for _, row in result_frame.iterrows()
        ]

    if operation == "count":
        value = len(frame) if not value_column else frame[value_column].count()
    else:
        value = getattr(frame[value_column], operation)()
    if pd.isna(value):
        raise ValueError("集計対象行がありません")
    return {"value": _rounded_value(value, round_digits)}


def _rounded_value(value, digits: int):
    numeric = float(value)
    if digits < 0:
        return _json_value(value)
    rounded = Decimal(str(numeric)).quantize(
        Decimal(1).scaleb(-digits),
        rounding=ROUND_HALF_UP,
    )
    return int(rounded) if digits == 0 else float(rounded)
