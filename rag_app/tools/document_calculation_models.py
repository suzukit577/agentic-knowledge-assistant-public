"""文書計算ツールの入力形式と、内部で使う数値情報を定義する"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

# 任意式を受けず、列挙した演算と発行済みIDだけをAgent契約にする


class EmptyInput(BaseModel):
    """引数を取らないtoolのschema"""


class ListCalculationDocumentsInput(BaseModel):
    """数値factを読む候補文書を絞り込む入力"""

    name_contains: str = Field(
        description="ファイル名に含まれる文字。指定しない場合は空文字"
    )
    extensions: list[Literal[".docx", ".pdf", ".pptx"]] = Field(
        description="対象拡張子。指定しない場合は空配列"
    )
    collection: str = Field(description="collection。指定しない場合は空文字")
    role: str = Field(description="role。指定しない場合は空文字")
    limit: int = Field(description="返すファイル数。1から30")


class SearchDocumentFactsInput(BaseModel):
    """選択した1文書からlabel付き数値factを探す入力"""

    document_id: str = Field(description="列挙結果から選んだ1文書のdocument ID")
    query_terms: list[str] = Field(description="数値labelを探す1から5個の検索語")
    limit: int = Field(description="返す数値fact数。1から20")


class CalculationStep(BaseModel):
    """発行済みvalue IDだけを参照する1つの許可済み演算"""

    operation: Literal[
        "add",
        "subtract",
        "multiply",
        "divide",
        "absolute_difference",
    ] = Field(description="許可された演算")
    left_id: str = Field(description="value IDまたは先行するstep_N")
    right_id: str = Field(description="value IDまたは先行するstep_N")


class CalculateDocumentValuesInput(BaseModel):
    """許可済み演算を順番に実行して最終値を求める入力"""

    steps: list[CalculationStep] = Field(description="順番に実行する1から8個の演算")
    decimal_places: int = Field(description="最終結果を丸める小数桁。0から12")


@dataclass(frozen=True)
class CalculationValue:
    """計算に使える値と、その根拠・単位を保持する内部record"""

    value_id: str
    value: Decimal
    unit: str
    tax_basis: str | None
    document_id: str | None
    title: str
    locator: str
    label: str
    content: str
    source_ids: tuple[str, ...]
