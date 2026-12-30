"""Define inputs and internal numeric data for document calculations."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Limit the agent contract to listed operations and issued IDs without accepting arbitrary expressions.


class EmptyInput(BaseModel):
    """Schema for a tool with no arguments."""


class ListCalculationDocumentsInput(BaseModel):
    """Filter candidate documents for numeric fact extraction."""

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
    """Find labeled numeric facts in one selected document."""

    document_id: str = Field(description="列挙結果から選んだ1文書のdocument ID")
    query_terms: list[str] = Field(description="数値labelを探す1から5個の検索語")
    limit: int = Field(description="返す数値fact数。1から20")


class CalculationStep(BaseModel):
    """One allowed operation on previously issued value IDs."""

    model_config = ConfigDict(
        json_schema_extra={
            "description": "発行済みvalue IDだけを参照する1つの許可済み演算"
        }
    )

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
    """Execute allowed operations in sequence to obtain the final value."""

    steps: list[CalculationStep] = Field(description="順番に実行する1から8個の演算")
    decimal_places: int = Field(description="最終結果を丸める小数桁。0から12")


@dataclass(frozen=True)
class CalculationValue:
    """Internal record of a usable value, its evidence and unit."""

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
