"""Read pivot metadata and identify rows with minimum or maximum values."""

import math

from openpyxl.utils import get_column_letter, range_boundaries

from rag_app.tools.spreadsheet_common import _is_total_label, _json_value, _normalize


def _pivot_metadata(pivot) -> dict:
    cache_source = getattr(getattr(pivot, "cache", None), "cacheSource", None)
    worksheet_source = (
        getattr(cache_source, "worksheetSource", None) if cache_source else None
    )
    return {
        "name": pivot.name,
        "range": pivot.location.ref,
        "source_sheet": getattr(worksheet_source, "sheet", None),
        "source_range": getattr(worksheet_source, "ref", None),
        "row_fields": _pivot_row_fields(pivot),
        "value_fields": [
            field.name
            for field in (pivot.dataFields or [])
            if getattr(field, "name", None)
        ],
    }


def _pivot_row_fields(pivot) -> list[str]:
    cache_fields = getattr(getattr(pivot, "cache", None), "cacheFields", None) or []
    result = []
    for row_field in pivot.rowFields or []:
        index = getattr(row_field, "x", -1)
        if 0 <= index < len(cache_fields):
            name = getattr(cache_fields[index], "name", None)
            if name:
                result.append(str(name))
    return result


def _find_pivot_extreme_rows(
    sheet,
    pivot_range: str,
    first_data_col: int,
    row_fields: list[str],
    value_field: str,
    direction: str,
) -> list[dict]:
    min_col, min_row, max_col, max_row = range_boundaries(pivot_range)
    metric_columns = [
        column
        for column in range(min_col, max_col + 1)
        if _normalize(str(sheet.cell(min_row, column).value)) == _normalize(value_field)
    ]
    if len(metric_columns) != 1:
        raise ValueError("Pivot sheet内の値field列を一意に特定できません")
    metric_column = metric_columns[0]
    label_columns = [min_col + offset for offset in range(int(first_data_col or 0))]
    if not label_columns:
        raise ValueError("PivotTableの行ラベル列を取得できません")

    candidates = []
    state: list[object | None] = [None] * len(row_fields)
    compact = len(label_columns) == 1 and len(row_fields) > 1
    for row_index in range(min_row + 1, max_row + 1):
        if compact:
            cell = sheet.cell(row_index, label_columns[0])
            label = cell.value
            if label is None:
                continue
            level = int(cell.alignment.indent or 0)
            if not 0 <= level < len(state):
                continue
            state[level] = label
            for deeper in range(level + 1, len(state)):
                state[deeper] = None
            if level != len(state) - 1:
                continue
        else:
            if len(label_columns) != len(state):
                raise ValueError("PivotTableの行fieldとラベル列が一致しません")
            for level, column in enumerate(label_columns):
                label = sheet.cell(row_index, column).value
                if label is None:
                    continue
                state[level] = label
                for deeper in range(level + 1, len(state)):
                    state[deeper] = None

        if any(value is None for value in state):
            continue
        if any(_is_total_label(value) for value in state):
            continue
        metric = sheet.cell(row_index, metric_column).value
        if not isinstance(metric, (int, float)) or isinstance(metric, bool):
            continue
        if not math.isfinite(float(metric)):
            continue
        candidates.append((float(metric), row_index, tuple(state)))

    if not candidates:
        raise ValueError("PivotTableから比較可能な最下層行を取得できません")
    extreme_value = (
        max(value for value, _, _ in candidates)
        if direction == "max"
        else min(value for value, _, _ in candidates)
    )
    # Read displayed pivot values without recalculating caches or changing source files.
    matches = [
        {
            "conditions": [
                {"field": field, "value": _json_value(value)}
                for field, value in zip(row_fields, state, strict=True)
            ],
            "value": _json_value(sheet.cell(row, metric_column).value),
            "cell": f"{get_column_letter(metric_column)}{row}",
        }
        for value, row, state in candidates
        if value == extreme_value
    ]
    if len(matches) > 20:
        raise ValueError("最大・最小が同値の行が多すぎます")
    return matches


def _deterministic_pivot_answer(
    matches: list[dict],
    value_field: str,
) -> str | None:
    """Format a unique pivot extreme with its conditions and aggregation target."""

    condition_answer = _deterministic_pivot_condition_answer(matches)
    if condition_answer is None:
        return None
    return f"{condition_answer}で抽出されたデータに対する{value_field}"


def _deterministic_pivot_condition_answer(
    matches: list[dict],
) -> str | None:
    """Format just the hierarchy conditions for a unique pivot extreme."""

    if len(matches) != 1:
        return None
    conditions = matches[0].get("conditions")
    if not isinstance(conditions, list) or not conditions:
        return None
    parts = []
    for condition in conditions:
        if not isinstance(condition, dict):
            return None
        field = condition.get("field")
        if not isinstance(field, str) or "value" not in condition:
            return None
        parts.append(f"{field}={condition['value']}")
    return "、".join(parts)
