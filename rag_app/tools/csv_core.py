"""Load, validate and filter one CSV."""

import pandas as pd

from rag_app.tools.csv_helpers import _json_value
from rag_app.tools.csv_models import FilterCondition
from rag_app.workspace_models import DocumentRecord

MAX_CSV_ROWS = 100_000
MAX_CSV_COLUMNS = 256


class CsvCoreMixin:
    """Refer to the same snapshot throughout a request."""

    def __init__(self, record: DocumentRecord):
        if record.extension != ".csv":
            raise ValueError("CSV文書だけを指定してください")
        self.record = record
        # Use paths only in this layer after resolving opaque IDs and keep them out of agent responses.
        self.csv_path = record.local_path
        # Use one snapshot per request to keep the population consistent across calls.
        frame = pd.read_csv(record.local_path, nrows=MAX_CSV_ROWS + 1)
        if len(frame) > MAX_CSV_ROWS:
            raise ValueError(f"CSVが{MAX_CSV_ROWS}行の上限を超えています")
        if len(frame.columns) > MAX_CSV_COLUMNS:
            raise ValueError(f"CSVが{MAX_CSV_COLUMNS}列の上限を超えています")
        self.frame = frame

    def inspect(self) -> dict:
        columns = []
        for name in self.frame.columns:
            series = self.frame[name]
            item = {
                "name": str(name),
                "dtype": str(series.dtype),
                "non_null": int(series.notna().sum()),
                "unique_count": int(series.nunique(dropna=True)),
            }
            if pd.api.types.is_numeric_dtype(series):
                item["min"] = _json_value(series.min())
                item["max"] = _json_value(series.max())
            columns.append(item)
        return {
            "ok": True,
            "document_id": self.record.document_id,
            "title": self.record.title,
            "row_count": len(self.frame),
            "columns": columns,
        }

    def distinct_values(self, column: str, limit: int) -> dict:
        self._require_columns([column])
        if not 1 <= limit <= 50:
            raise ValueError("limitは1から50の範囲で指定してください")

        values = self.frame[column].dropna().unique().tolist()
        values = sorted(values, key=lambda value: str(value))
        return {
            "ok": True,
            "column": column,
            "unique_count": len(values),
            "values": [_json_value(value) for value in values[:limit]],
            "truncated": len(values) > limit,
        }

    def _apply_filters(self, filters: list[FilterCondition]) -> pd.DataFrame:
        filtered = self.frame
        for condition in filters:
            self._require_columns([condition.column])
            series = filtered[condition.column]
            value = self._coerce_filter_value(series, condition.value)

            if condition.operator == "eq":
                mask = series == value
            elif condition.operator == "ne":
                mask = series != value
            elif condition.operator == "contains":
                mask = series.astype("string").str.contains(
                    str(value),
                    regex=False,
                    na=False,
                )
            else:
                comparable = pd.to_numeric(series, errors="coerce")
                numeric_value = float(value)
                if condition.operator == "gt":
                    mask = comparable > numeric_value
                elif condition.operator == "gte":
                    mask = comparable >= numeric_value
                elif condition.operator == "lt":
                    mask = comparable < numeric_value
                else:
                    mask = comparable <= numeric_value
            filtered = filtered.loc[mask]
        return filtered

    @staticmethod
    def _coerce_filter_value(series: pd.Series, value: object) -> object:
        if pd.api.types.is_integer_dtype(series):
            return int(value)
        if pd.api.types.is_float_dtype(series):
            return float(value)
        if pd.api.types.is_bool_dtype(series):
            if isinstance(value, bool):
                return value
            if str(value).lower() in {"true", "1"}:
                return True
            if str(value).lower() in {"false", "0"}:
                return False
            raise ValueError(f"{value}をboolへ変換できません")
        return str(value)

    def _require_columns(self, columns: list[str]) -> None:
        missing = [column for column in columns if column not in self.frame.columns]
        if missing:
            raise ValueError(f"存在しない列です: {missing}")
