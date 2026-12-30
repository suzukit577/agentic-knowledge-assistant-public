"""Define spreadsheet tool inputs and internal workbook records."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ListSpreadsheetsInput(BaseModel):
    """Filter snapshot workbooks by display name."""

    name_contains: str = Field(
        description="workbook名に含まれる文字。指定しない場合は空文字"
    )
    limit: int = Field(description="返すworkbook数。1から20")


class InspectWorkbookInput(BaseModel):
    """Inspect worksheets by issued workbook ID."""

    workbook_id: str = Field(description="list_spreadsheetsが返したworkbook_id")


class SheetInput(BaseModel):
    """Select a previously listed workbook and sheet."""

    workbook_id: str = Field(description="list_spreadsheetsが返したworkbook_id")
    sheet_id: str = Field(description="inspect_workbookが返したsheet_id")


class FindPivotExtremeInput(SheetInput):
    """Find an extreme in the value field of an existing pivot table."""

    value_field: str = Field(description="inspect_workbookのPivot情報にある値field名")
    direction: Literal["max", "min"] = Field(description="最大または最小")


class SheetFilter(BaseModel):
    """One column condition applied with AND to a table aggregation."""

    model_config = ConfigDict(
        json_schema_extra={"description": "表集計へAND適用する1つの列filter"}
    )

    column: str = Field(description="inspect_workbookが返した列名")
    operator: Literal["eq", "ne", "gt", "gte", "lt", "lte"] = Field(
        description="比較演算子"
    )
    value: str | int | float | bool = Field(description="比較する値")


class AggregateSheetInput(SheetInput):
    """Filter and group a worksheet table for aggregation."""

    header_row: int = Field(description="inspect_workbookが返したheader候補の行番号")
    filters: list[SheetFilter] = Field(description="すべてANDで適用するfilter")
    group_by: list[str] = Field(description="group化する列。不要なら空配列")
    value_column: str = Field(
        description="集計する列。countで列を指定しない場合は空文字"
    )
    operation: Literal["mean", "sum", "min", "max", "count"] = Field(
        description="集計方法"
    )
    sort: Literal["none", "value_asc", "value_desc"] = Field(
        description="group結果の並び順"
    )
    limit: int = Field(description="group結果の先頭件数。無制限は0、最大100")
    round_digits: int = Field(description="丸める小数桁。丸めない場合は-1、0から10")


class CalculateScheduleIntervalInput(SheetInput):
    """Compute days between two scheduled events using explicit selection rules."""

    header_row: int = Field(description="inspect_workbookが返したheader候補の行番号")
    start_event: str = Field(description="検索補助語にある開始イベントの正式名称")
    start_occurrence: Literal["first", "last", "unique"] = Field(
        description="開始イベントが複数行にある場合の選択方法"
    )
    start_date_column: str = Field(description="開始イベントの日付を読む列名")
    end_event: str = Field(description="検索補助語にある終了イベントの正式名称")
    end_occurrence: Literal["first", "last", "unique"] = Field(
        description="終了イベントが複数行にある場合の選択方法"
    )
    end_date_column: str = Field(description="終了イベントの日付を読む列名")
    counting: Literal["inclusive", "exclusive"] = Field(
        description="両端の日を含む場合inclusive、日付差だけならexclusive"
    )


@dataclass(frozen=True)
class WorkbookRecord:
    """Associate an opaque document ID with a path only inside the application."""

    workbook_id: str
    # Keep real paths in internal toolkit records and out of agent schemas.
    path: Path
    title: str
    collection: str
    role: str
