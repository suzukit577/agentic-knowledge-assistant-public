"""Register conversation history endpoints for listing, retrieval and deletion."""

import logging
from typing import Annotated

from fastapi import FastAPI, Query, Request, Response
from fastapi import Path as ApiPath

from rag_app.application import new_request_id
from rag_app.web.responses import _detail_response, _error_response, _summary_response
from rag_app.web.schemas import (
    ConversationDetailResponse,
    ConversationListResponse,
    ErrorResponse,
)

LOGGER = logging.getLogger(__name__)
ConversationId = Annotated[str, ApiPath(pattern=r"^conv_[0-9a-f]{32}$")]
API_PREFIX = "/api/v1"


def register_conversation_routes(api: FastAPI) -> None:
    """Register history routes for a single local user without authentication."""

    @api.get(
        f"{API_PREFIX}/conversations",
        response_model=ConversationListResponse,
        responses={
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def list_conversations(
        request: Request,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        include_inactive: bool = False,
    ):
        request_id = new_request_id()
        store = request.app.state.conversation_store
        application = request.app.state.application
        if store is None or application is None:
            return _error_response(
                503,
                "service_unavailable",
                "Conversation history is not ready.",
                request_id,
            )
        # Expose a request ID for log correlation and omit database exception details.
        try:
            conversations = store.list_conversations(
                limit=limit,
                snapshot_id=(
                    None if include_inactive else application.snapshot.snapshot_id
                ),
            )
        except Exception as error:  # noqa: BLE001
            LOGGER.error(
                "Conversation list failed request_id=%s type=%s",
                request_id,
                type(error).__name__,
            )
            return _error_response(
                500,
                "internal_error",
                "Could not load conversation history.",
                request_id,
            )
        return ConversationListResponse(
            conversations=[_summary_response(item) for item in conversations]
        )

    @api.get(
        f"{API_PREFIX}/conversations/{{conversation_id}}",
        response_model=ConversationDetailResponse,
        responses={
            404: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def get_conversation(conversation_id: ConversationId, request: Request):
        request_id = new_request_id()
        store = request.app.state.conversation_store
        application = request.app.state.application
        if store is None or application is None:
            return _error_response(
                503,
                "service_unavailable",
                "Conversation history is not ready.",
                request_id,
            )
        try:
            conversation = store.get_conversation(
                conversation_id,
                snapshot_id=application.snapshot.snapshot_id,
            )
        except Exception as error:  # noqa: BLE001
            LOGGER.error(
                "Conversation read failed request_id=%s type=%s",
                request_id,
                type(error).__name__,
            )
            return _error_response(
                500,
                "internal_error",
                "Could not load conversation history.",
                request_id,
            )
        if conversation is None:
            return _error_response(
                404,
                "conversation_not_found",
                "Conversation not found.",
                request_id,
            )
        return _detail_response(conversation)

    @api.delete(
        f"{API_PREFIX}/conversations/{{conversation_id}}",
        status_code=204,
        responses={
            404: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def delete_conversation(conversation_id: ConversationId, request: Request):
        request_id = new_request_id()
        store = request.app.state.conversation_store
        application = request.app.state.application
        if store is None or application is None:
            return _error_response(
                503,
                "service_unavailable",
                "Conversation history is not ready.",
                request_id,
            )
        try:
            deleted = store.delete_conversation(
                conversation_id,
                # Allow a local user with the opaque ID to delete conversations from older snapshots.
                snapshot_id=None,
            )
        except Exception as error:  # noqa: BLE001
            LOGGER.error(
                "Conversation delete failed request_id=%s type=%s",
                request_id,
                type(error).__name__,
            )
            return _error_response(
                500,
                "internal_error",
                "Could not delete the conversation.",
                request_id,
            )
        if not deleted:
            return _error_response(
                404,
                "conversation_not_found",
                "Conversation not found.",
                request_id,
            )
        return Response(status_code=204)
