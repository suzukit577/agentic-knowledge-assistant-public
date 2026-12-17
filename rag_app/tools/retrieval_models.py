"""登録済み文書の検索ツールが受け付ける、上限付きの入力形式を定義する"""

from pydantic import BaseModel, ConfigDict, Field


class _StrictInput(BaseModel):
    """LLMが未定義引数を追加することを拒否する基底schema"""

    model_config = ConfigDict(extra="forbid")


class ListDocumentsInput(_StrictInput):
    """公開metadataで検索対象を絞る入力"""

    name_contains: str = Field(max_length=200)
    extensions: list[str] = Field(max_length=12)
    collection: str = Field(max_length=100)
    role: str = Field(max_length=100)
    limit: int = Field(ge=1, le=50)


class DiscoverDocumentsInput(_StrictInput):
    """資料名を知らない質問をworkspace全体から探す入力"""

    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(ge=1, le=10)


class SearchDocumentsInput(_StrictInput):
    """列挙済みdocument IDだけをvector検索する入力"""

    query: str = Field(min_length=1, max_length=500)
    document_ids: list[str] = Field(min_length=1, max_length=20)
    limit: int = Field(ge=1, le=10)


class ReadDocumentSectionInput(_StrictInput):
    """Plain text文書の行範囲を追加取得する入力"""

    document_id: str = Field(pattern=r"^doc_[0-9a-f]{32,64}$")
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
