"""Scan all CSV groups for the largest or smallest aggregate."""

import pandas as pd

from rag_app.tools.csv_helpers import _deterministic_group_answer, _json_value
from rag_app.tools.csv_models import FilterCondition

MAX_RESULT_ROWS = 100


class CsvExtremeMixin:
    """Compare every group before applying limits and report ties explicitly."""

    def find_group_extreme(
        self,
        filters: list[FilterCondition],
        group_by: list[str],
        value_column: str,
        operation: str,
        direction: str,
    ) -> dict:
        """Return groups at the maximum or minimum after comparing all groups without truncation."""

        if not group_by:
            raise ValueError("group_byを1列以上指定してください")
        if len(set(group_by)) != len(group_by):
            raise ValueError("group_byに同じ列を重複指定できません")
        self._require_columns(group_by)
        if value_column:
            self._require_columns([value_column])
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
        if direction not in {"max", "min"}:
            raise ValueError("directionはmaxまたはminを指定してください")
        if operation != "count" and not value_column:
            raise ValueError("この集計にはvalue_columnが必要です")

        filtered = self._apply_filters(filters)
        common = {
            "document_id": self.record.document_id,
            "title": self.record.title,
            "source_row_count": len(self.frame),
            "filtered_row_count": len(filtered),
            "filters": [item.model_dump() for item in filters],
            "group_by": group_by,
            "value_column": value_column,
            "operation": operation,
            "direction": direction,
            "result_truncated": False,
        }
        if filtered.empty:
            return {
                "ok": False,
                "status": "empty",
                "error": "filter結果が0行です",
                **common,
            }

        if operation == "count" and not value_column:
            values = None
        else:
            values = filtered[value_column]
            if operation in {"mean", "sum", "median"}:
                values = pd.to_numeric(values, errors="coerce")
        result = self._group_aggregate(
            filtered,
            values,
            group_by,
            value_column,
            operation,
        )
        row_counts = (
            filtered.groupby(group_by, dropna=False)
            .size()
            .reset_index(name="_row_count")
        )
        result = result.merge(row_counts, on=group_by, how="left")
        numeric_values = pd.to_numeric(result["_value"], errors="coerce")
        comparable = result.loc[numeric_values.notna()].copy()
        comparable["_numeric_value"] = numeric_values.loc[numeric_values.notna()]
        missing_aggregate_count = len(result) - len(comparable)
        missing_group_count = int(result[group_by].isna().any(axis=1).sum())
        counts = {
            "group_count": len(result),
            "comparable_group_count": len(comparable),
            "missing_aggregate_count": missing_aggregate_count,
            "missing_group_count": missing_group_count,
        }
        if comparable.empty:
            return {
                "ok": False,
                "status": "no_comparable_values",
                "error": "比較できるgroup集計値がありません",
                **common,
                **counts,
            }

        extreme_value = (
            comparable["_numeric_value"].max()
            if direction == "max"
            else comparable["_numeric_value"].min()
        )
        # Use relative tolerance to avoid breaking ties on small floating-point differences.
        tolerance = max(1e-12, abs(float(extreme_value)) * 1e-12)
        matches_frame = comparable.loc[
            (comparable["_numeric_value"] - extreme_value).abs() <= tolerance
        ]
        if len(matches_frame) > MAX_RESULT_ROWS:
            return {
                "ok": False,
                "status": "too_many_matches",
                "error": f"同率の極値groupが{MAX_RESULT_ROWS}件を超えました",
                "match_count": len(matches_frame),
                **common,
                **counts,
            }

        matches = []
        for record in matches_frame.to_dict(orient="records"):
            matches.append(
                {
                    "group": {
                        column: _json_value(record[column]) for column in group_by
                    },
                    "value": _json_value(record["_value"]),
                    "row_count": int(record["_row_count"]),
                }
            )
        has_missing_group_key = any(
            any(value is None for value in match["group"].values()) for match in matches
        )
        if len(matches) == 1 and has_missing_group_key:
            status = "missing_group_key"
        elif len(matches) == 1:
            status = "unique"
        else:
            status = "tie"
        response = {
            "ok": True,
            "status": status,
            "extreme_value": _json_value(extreme_value),
            "match_count": len(matches),
            "matches": matches,
            **common,
            **counts,
        }
        answer = _deterministic_group_answer(matches, group_by)
        if status == "unique" and answer is not None:
            response["answer"] = answer
            response["answer_is_deterministic"] = True
        return response
