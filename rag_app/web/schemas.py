"""Define FastAPI request and response schemas for the UI."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from rag_app.application import MAX_QUESTION_CHARS


class TurnCreateRequest(BaseModel):
    """Accept only a question when creating a turn and reject unknown fields."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)

    @field_validator("question")
    @classmethod
    def strip_and_require_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be blank")
        return value


# These fields also define the HTTP allowlist. Keep internal traces and real paths out.
class SourceResponse(BaseModel):
    """Public evidence reference without absolute paths."""

    document_id: str
    title: str
    publisher: str | None = None
    source_url: str | None = None
    locator: str | None = None


class EventResponse(BaseModel):
    """Public activity summary without raw tool inputs or outputs."""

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
    """Public turn containing a question and sanitized answer."""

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
    """Conversation list entry without message bodies."""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int
    snapshot_id: str


class ConversationDetailResponse(ConversationSummaryResponse):
    """Conversation details with a summary and stored turns."""

    turns: list[TurnResponse]


class ConversationListResponse(BaseModel):
    """Conversation summaries ordered by update time."""

    conversations: list[ConversationSummaryResponse]


class DocumentResponse(BaseModel):
    """Public catalog fields without source paths or text."""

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
    """Catalog response including filters and pagination."""

    items: list[DocumentResponse]
    total: int
    limit: int
    offset: int
    collections: list[str]


class HealthResponse(BaseModel):
    """Readiness response available only when startup dependencies are ready."""

    status: Literal["ready"]
    model: str
    snapshot_id: str
    index_fingerprint: str
    document_count: int
    stale_document_count: int
    answer_timeout_seconds: float = Field(gt=0)


class ErrorResponse(BaseModel):
    """Shared error envelope that hides internal exceptions."""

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
