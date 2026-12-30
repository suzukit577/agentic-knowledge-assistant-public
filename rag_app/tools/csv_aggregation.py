"""Compute CSV aggregates and select rows nearest a target value."""

import pandas as pd

from rag_app.tools.csv_helpers import _json_value, _rounded_value
from rag_app.tools.csv_models import FilterCondition

MAX_RESULT_ROWS = 100


class CsvAggregationMixin:
    """Aggregate deterministically using only declarative filters and grouping."""

    def aggregate(
        self,
        filters: list[FilterCondition],
        group_by: list[str],
        value_column: str,
        operation: str,
        sort: str,
        limit: int,
        round_digits: int,
    ) -> dict:
        self._require_columns(group_by)
        if value_column:
            self._require_columns([value_column])
        if not 0 <= limit <= MAX_RESULT_ROWS:
            raise ValueError(f"limitは0から{MAX_RESULT_ROWS}の範囲で指定してください")
        if not -1 <= round_digits <= 10:
            raise ValueError("round_digitsは-1から10の範囲で指定してください")
        if operation not in {
            "mean",
            "sum",
            "min",
            "max",
            "count",
            "median",
            "std",
            "nunique",
        }:
            raise ValueError(f"未対応の集計です: {operation}")

        # Apply filters once before aggregation so every group uses identical conditions.
        filtered = self._apply_filters(filters)
        if filtered.empty:
            raise ValueError("filter結果が0行です")

        if operation == "count" and not value_column:
            values = None
        else:
            if not value_column:
                raise ValueError("この集計にはvalue_columnが必要です")
            values = filtered[value_column]
            if operation in {"mean", "sum", "median"}:
                values = pd.to_numeric(values, errors="coerce")

        if group_by:
            result = self._group_aggregate(
                filtered,
                values,
                group_by,
                value_column,
                operation,
            )
            if sort == "value_asc":
                result = result.sort_values("_value", ascending=True)
            elif sort == "value_desc":
                result = result.sort_values("_value", ascending=False)
            total_group_count = len(result)
            result = result.head(limit or MAX_RESULT_ROWS)
            rows = []
            for record in result.to_dict(orient="records"):
                record["value"] = _rounded_value(
                    record.pop("_value"),
                    round_digits,
                )
                rows.append(_json_value(record))
            calculation_result: object = rows
            result_truncated = total_group_count > len(result)
        else:
            result = self._aggregate_series(values, filtered, operation)
            calculation_result = {
                "value": _rounded_value(result, round_digits),
                "raw_value": _json_value(result),
            }
            result_truncated = False

        return {
            "ok": True,
            "document_id": self.record.document_id,
            "title": self.record.title,
            "source_row_count": len(self.frame),
            "filtered_row_count": len(filtered),
            "filters": [item.model_dump() for item in filters],
            "group_by": group_by,
            "value_column": value_column,
            "operation": operation,
            "result": calculation_result,
            "result_truncated": result_truncated,
        }

    def nearest_rows(
        self,
        filters: list[FilterCondition],
        value_column: str,
        target: float,
        return_columns: list[str],
    ) -> dict:
        self._require_columns([value_column, *return_columns])
        if not return_columns:
            raise ValueError("return_columnsを1列以上指定してください")

        filtered = self._apply_filters(filters)
        values = pd.to_numeric(filtered[value_column], errors="coerce")
        distances = (values - target).abs()
        minimum = distances.min()
        if pd.isna(minimum):
            raise ValueError("距離を計算できる数値がありません")

        nearest = filtered.loc[(distances - minimum).abs() < 1e-12, return_columns]
        if len(nearest) > MAX_RESULT_ROWS:
            raise ValueError(f"最近傍行が{MAX_RESULT_ROWS}件を超えました")
        return {
            "ok": True,
            "document_id": self.record.document_id,
            "title": self.record.title,
            "source_row_count": len(self.frame),
            "filtered_row_count": len(filtered),
            "filters": [item.model_dump() for item in filters],
            "value_column": value_column,
            "target": target,
            "minimum_distance": _json_value(minimum),
            "rows": _json_value(nearest.to_dict(orient="records")),
        }

    def _group_aggregate(
        self,
        frame: pd.DataFrame,
        values: pd.Series | None,
        group_by: list[str],
        value_column: str,
        operation: str,
    ) -> pd.DataFrame:
        if operation == "count" and values is None:
            return (
                frame.groupby(group_by, dropna=False).size().reset_index(name="_value")
            )

        working = frame.assign(_tool_value=values)
        grouped = working.groupby(group_by, dropna=False)["_tool_value"]
        if operation == "nunique":
            result = grouped.nunique()
        else:
            result = grouped.agg(operation)
        return result.reset_index(name="_value")

    @staticmethod
    def _aggregate_series(
        values: pd.Series | None,
        frame: pd.DataFrame,
        operation: str,
    ) -> object:
        if operation == "count" and values is None:
            return len(frame)
        if operation == "nunique":
            return values.nunique(dropna=True)
        return values.agg(operation)
