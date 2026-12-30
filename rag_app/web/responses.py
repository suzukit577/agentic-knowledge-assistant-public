"""Convert internal values to public HTTP responses."""

from dataclasses import replace

from fastapi.responses import JSONResponse

from rag_app.application import DemoAnswer
from rag_app.conversation_models import (
    ConversationDetail,
    ConversationSummary,
    StoredTurn,
)
from rag_app.web.schemas import (
    ConversationDetailResponse,
    ConversationSummaryResponse,
    DocumentResponse,
    ErrorResponse,
    EventResponse,
    SourceResponse,
    TurnResponse,
)
from rag_app.workspace_models import PublicDocument

# Build responses from public fields only and exclude raw traces and absolute paths.


def _web_answer(answer: DemoAnswer) -> DemoAnswer:
    """Standardize the web abstention message before storage and delivery while preserving Japanese evaluation answers."""

    if (
        answer.verifier_status == "deterministic_absence"
        and answer.answer == "該当なし"
    ):
        return replace(answer, answer="No matching documents found.")
    if answer.outcome != "fallback":
        return answer
    return replace(
        answer,
        answer=(
            "I could not find enough evidence in the documents to answer. "
            "Please specify the document or give more detail about what to check."
        ),
    )


def _turn_response(
    stored_turn: StoredTurn,
    answer: DemoAnswer | None = None,
) -> TurnResponse:
    return TurnResponse(
        conversation_id=stored_turn.conversation_id,
        turn_id=stored_turn.turn_id,
        created_at=stored_turn.created_at,
        # Build the response from stored_turn so reloading displays the same answer.
        # Read events from the answer for this response only.
        request_id=stored_turn.request_id,
        question=stored_turn.question,
        answer=stored_turn.answer,
        outcome=stored_turn.outcome,
        route=stored_turn.route,
        verifier_status=stored_turn.verifier_status,
        sources=[
            SourceResponse(
                document_id=source.document_id,
                title=source.title,
                publisher=source.publisher,
                source_url=source.source_url,
                locator=source.locator,
            )
            # Use the same sanitized sources in the immediate response and the stored turn.
            for source in stored_turn.sources
        ],
        events=[
            EventResponse(
                stage=event.stage,
                status=event.status,
                label=event.label,
                reason=event.reason,
            )
            for event in (() if answer is None else answer.events)
        ],
        elapsed_ms=stored_turn.elapsed_ms,
    )


def _summary_response(summary: ConversationSummary) -> ConversationSummaryResponse:
    return ConversationSummaryResponse(
        conversation_id=summary.conversation_id,
        title=summary.title,
        created_at=summary.created_at,
        updated_at=summary.updated_at,
        turn_count=summary.turn_count,
        snapshot_id=summary.snapshot_id,
    )


def _document_response(item: PublicDocument) -> DocumentResponse:
    return DocumentResponse(
        document_id=item.document_id,
        title=item.title,
        collection=item.collection,
        role=item.role,
        extension=item.extension,
        publisher=item.publisher,
        source_url=item.source_url,
        license_name=item.license_name,
        license_url=item.license_url,
        capabilities=list(item.capabilities),
    )


def _detail_response(detail: ConversationDetail) -> ConversationDetailResponse:
    return ConversationDetailResponse(
        **_summary_response(detail).model_dump(),
        turns=[_turn_response(turn) for turn in detail.turns],
    )


def _error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str,
) -> JSONResponse:
    body = ErrorResponse(
        request_id=request_id,
        code=code,
        message=message,
    )
    return JSONResponse(status_code=status_code, content=body.model_dump())
