"""画面へ公開するFastAPIのリクエスト・レスポンス形式"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from rag_app.application import MAX_QUESTION_CHARS


class TurnCreateRequest(BaseModel):
    """作成するturnの質問だけを受け付け、未知fieldは拒否する"""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)

    @field_validator("question")
    @classmethod
    def strip_and_require_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be blank")
        return value


# 以下はHTTPへ出してよいfieldのallowlistでもある。内部traceや実pathを追加しない
class SourceResponse(BaseModel):
    """絶対pathを除いた、回答根拠の公開用参照情報"""

    document_id: str
    title: str
    publisher: str | None = None
    source_url: str | None = None
    locator: str | None = None


class EventResponse(BaseModel):
    """raw tool入出力を含まない、公開用の実行概要event"""

    stage: Literal[
        "context",
        "planning",
        "acting",
        "observing",
        "grading",
        "verification",
        "answer",
    ]
    status: Literal["started", "completed", "failed"]
    label: str = Field(max_length=160)
    reason: str | None = Field(default=None, max_length=160)


class TurnResponse(BaseModel):
    """質問と安全化済み回答を持つturn resourceの公開DTO"""

    conversation_id: str
    turn_id: str
    created_at: str
    request_id: str
    question: str
    answer: str
    outcome: Literal["answered", "fallback"]
    route: str
    verifier_status: Literal[
        "accept",
        "revised",
        "deterministic_tool_answer",
        "deterministic_absence",
        "reject",
        "not_run",
    ]
    sources: list[SourceResponse]
    events: list[EventResponse]
    elapsed_ms: int


class ConversationSummaryResponse(BaseModel):
    """本文を含まない会話一覧向けsummary"""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int
    snapshot_id: str


class ConversationDetailResponse(ConversationSummaryResponse):
    """会話summaryと保存済みturnを返す詳細DTO"""

    turns: list[TurnResponse]


class ConversationListResponse(BaseModel):
    """更新日時順の会話summary一覧"""

    conversations: list[ConversationSummaryResponse]


class DocumentResponse(BaseModel):
    """原本pathや本文を含まない資料catalogの公開項目"""

    document_id: str
    title: str
    collection: str
    role: str
    extension: str
    publisher: str | None = None
    source_url: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    capabilities: list[
        Literal[
            "semantic_search",
            "text_inspection",
            "table_analysis",
            "style_inspection",
            "image_inspection",
            "notebook_inspection",
            "multi_document_comparison",
            "deterministic_calculation",
        ]
    ]


class DocumentListResponse(BaseModel):
    """filter・pagination情報を含む資料catalog応答"""

    items: list[DocumentResponse]
    total: int
    limit: int
    offset: int
    collections: list[str]


class HealthResponse(BaseModel):
    """起動時依存が利用可能な場合だけ返すready応答"""

    status: Literal["ready"]
    model: str
    snapshot_id: str
    index_fingerprint: str
    document_count: int
    stale_document_count: int
    answer_timeout_seconds: float = Field(gt=0)


class ErrorResponse(BaseModel):
    """内部例外を露出しない共通error envelope"""

    request_id: str
    code: Literal[
        "invalid_request",
        "conversation_not_found",
        "turn_not_found",
        "busy",
        "forbidden_origin",
        "forbidden_client",
        "request_too_large",
        "timeout",
        "service_unavailable",
        "internal_error",
    ]
    message: str
