"""Define inputs accepted by CSV tools."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Separate schemas from calculation code to make permitted agent operations explicit.


class ListCsvDocumentsInput(BaseModel):
    """Filter workspace CSV files by display name."""

    name_contains: str = Field(description="titleに含まれる文字。全件なら空文字")
    limit: int = Field(description="返す件数。1から20")


class CsvDocumentInput(BaseModel):
    """Select a target CSV by opaque ID."""

    document_id: str = Field(description="list_csv_documentsが返したdocument ID")


class DistinctValuesInput(BaseModel):
    """Fetch a limited number of distinct values from a CSV column."""

    document_id: str = Field(description="list_csv_documentsが返したdocument ID")
    column: str = Field(description="inspect_csvが返した列名")
    limit: int = Field(description="返すdistinct値の上限。1から50")


class FilterCondition(BaseModel):
    """One filter applied with AND to a CSV aggregation."""

    model_config = ConfigDict(
        json_schema_extra={"description": "CSV集計へAND適用する1つのfilter条件"}
    )

    column: str = Field(description="filter対象の列名")
    operator: Literal["eq", "ne", "gt", "gte", "lt", "lte", "contains"] = Field(
        description="比較演算子"
    )
    value: str | int | float | bool = Field(description="比較する値")


class AggregateInput(BaseModel):
    """Filter and group CSV rows for deterministic aggregation."""

    document_id: str = Field(description="list_csv_documentsが返したdocument ID")
    filters: list[FilterCondition] = Field(
        description="すべて適用するfilter。不要なら空配列"
    )
    group_by: list[str] = Field(description="group化する列。不要なら空配列")
    value_column: str = Field(
        description="集計対象列。行数countの場合だけ空文字を指定可能"
    )
    operation: Literal[
        "mean",
        "sum",
        "min",
        "max",
        "count",
        "median",
        "std",
        "nunique",
    ]
    sort: Literal["value_asc", "value_desc", "none"] = Field(
        description="group集計結果の並び順"
    )
    limit: int = Field(description="返すgroup数。0は全件、最大100")
    round_digits: int = Field(
        description="丸める小数桁。丸めない場合は-1、整数への四捨五入は0"
    )


class NearestRowsInput(BaseModel):
    """Select rows closest to a reference value in a numeric column."""

    document_id: str = Field(description="list_csv_documentsが返したdocument ID")
    filters: list[FilterCondition] = Field(
        description="すべて適用するfilter。不要なら空配列"
    )
    value_column: str = Field(description="targetとの距離を計算する数値列")
    target: float = Field(description="距離の基準値")
    return_columns: list[str] = Field(description="最近傍行から返す列")


class GroupExtremeInput(BaseModel):
    """Select the maximum or minimum groups after aggregation."""

    document_id: str = Field(description="list_csv_documentsが返したdocument ID")
    filters: list[FilterCondition] = Field(
        description="すべて適用するfilter。不要なら空配列"
    )
    group_by: list[str] = Field(description="極値を比較するgroup列")
    value_column: str = Field(
        description="集計対象列。行数countの場合だけ空文字を指定可能"
    )
    operation: Literal[
        "mean",
        "sum",
        "min",
        "max",
        "count",
        "median",
        "std",
        "nunique",
    ]
    direction: Literal["max", "min"] = Field(description="最大または最小")
