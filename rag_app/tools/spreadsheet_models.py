"""表計算ツールの入力形式と、内部で使うブック情報を定義する"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class ListSpreadsheetsInput(BaseModel):
    """Snapshot内workbookの候補を表示名で絞り込む入力"""

    name_contains: str = Field(
        description="workbook名に含まれる文字。指定しない場合は空文字"
    )
    limit: int = Field(description="返すworkbook数。1から20")


class InspectWorkbookInput(BaseModel):
    """発行済みworkbook IDでsheet構造を確認する入力"""

    workbook_id: str = Field(description="list_spreadsheetsが返したworkbook_id")


class SheetInput(BaseModel):
    """列挙済みworkbookとsheetを指定する共通入力"""

    workbook_id: str = Field(description="list_spreadsheetsが返したworkbook_id")
    sheet_id: str = Field(description="inspect_workbookが返したsheet_id")


class FindPivotExtremeInput(SheetInput):
    """既存Pivot tableの値fieldから極値を選ぶ入力"""

    value_field: str = Field(description="inspect_workbookのPivot情報にある値field名")
    direction: Literal["max", "min"] = Field(description="最大または最小")


class SheetFilter(BaseModel):
    """表集計へAND適用する1つの列filter"""

    column: str = Field(description="inspect_workbookが返した列名")
    operator: Literal["eq", "ne", "gt", "gte", "lt", "lte"] = Field(
        description="比較演算子"
    )
    value: str | int | float | bool = Field(description="比較する値")


class AggregateSheetInput(SheetInput):
    """sheet内の表をfilter・group化して集計する入力"""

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
    """計画表の2event間の日数を一意な規則で計算する入力"""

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
    """Opaque document IDと実pathを内部だけで対応付けるrecord"""

    workbook_id: str
    # 実pathはToolkit内部recordに閉じ、Agent schemaに含めない
    path: Path
    title: str
    collection: str
    role: str
