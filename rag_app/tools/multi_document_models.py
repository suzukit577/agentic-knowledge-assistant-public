"""複数文書ツールの入力形式と内部で使う文書情報を定義する"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, Field


class ListMultiDocumentsInput(BaseModel):
    """公開metadataで複数文書の候補を絞り込む入力"""

    name_contains: str = Field(description="titleに含まれる文字。全件なら空文字")
    extensions: list[str] = Field(description="対象拡張子。全形式なら空配列")
    collection: str = Field(description="collection。全件なら空文字")
    role: str = Field(description="role。全件なら空文字")
    limit: int = Field(description="返す文書数。1から100")


class CompareDocumentsInput(BaseModel):
    """同じ形式の2文書をlocator単位で比較する入力"""

    first_document_id: str = Field(description="比較元のdocument ID")
    second_document_id: str = Field(description="比較先のdocument ID")
    limit: int = Field(description="返す変更数。1から50")


class SearchFactsInput(BaseModel):
    """選択済みの複数資料から数値fact候補を探す入力"""

    document_ids: list[str] = Field(description="調査対象のdocument ID。1から20件")
    query_terms: list[str] = Field(description="数値labelを探す検索語")
    limit: int = Field(description="返す一致segment数。1から30")


class CalculateDifferenceInput(BaseModel):
    """発行済みfact ID間の差だけを計算する入力"""

    minuend_fact_id: str = Field(description="差の終点となるfact ID")
    subtrahend_fact_id: str = Field(description="差の起点となるfact ID")
    decimal_places: int = Field(description="小数点以下の桁数。0から12")
    absolute: bool = Field(description="差の絶対値を返す場合はtrue")


@dataclass(frozen=True)
class MultiDocumentRecord:
    """Opaque IDと実pathをBackend内だけで対応付けるrecord"""

    document_id: str
    path: Path
    title: str
    collection: str
    role: str
    extension: str


@dataclass(frozen=True)
class NumericFact:
    """資料から抽出した数値と公開可能なsourceを保持する"""

    fact_id: str
    document_id: str
    title: str
    value: Decimal
    locator: str
    content: str
