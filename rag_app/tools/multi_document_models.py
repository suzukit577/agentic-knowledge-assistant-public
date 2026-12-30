"""Define multi-document inputs and internal document records."""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, Field


class ListMultiDocumentsInput(BaseModel):
    """Narrow document candidates using public metadata."""

    name_contains: str = Field(description="titleに含まれる文字。全件なら空文字")
    extensions: list[str] = Field(description="対象拡張子。全形式なら空配列")
    collection: str = Field(description="collection。全件なら空文字")
    role: str = Field(description="role。全件なら空文字")
    limit: int = Field(description="返す文書数。1から100")


class CompareDocumentsInput(BaseModel):
    """Compare two documents of the same format by locator."""

    first_document_id: str = Field(description="比較元のdocument ID")
    second_document_id: str = Field(description="比較先のdocument ID")
    limit: int = Field(description="返す変更数。1から50")


class SearchFactsInput(BaseModel):
    """Find candidate numeric facts in selected documents."""

    document_ids: list[str] = Field(description="調査対象のdocument ID。1から20件")
    query_terms: list[str] = Field(description="数値labelを探す検索語")
    limit: int = Field(description="返す一致segment数。1から30")


class CalculateDifferenceInput(BaseModel):
    """Calculate only the difference between values identified by issued fact IDs."""

    minuend_fact_id: str = Field(description="差の終点となるfact ID")
    subtrahend_fact_id: str = Field(description="差の起点となるfact ID")
    decimal_places: int = Field(description="小数点以下の桁数。0から12")
    absolute: bool = Field(description="差の絶対値を返す場合はtrue")


@dataclass(frozen=True)
class MultiDocumentRecord:
    """Associate an opaque ID with a file path only within the backend."""

    document_id: str
    path: Path
    title: str
    collection: str
    role: str
    extension: str


@dataclass(frozen=True)
class NumericFact:
    """Numeric value extracted from a document with a public source reference."""

    fact_id: str
    document_id: str
    title: str
    value: Decimal
    locator: str
    content: str
