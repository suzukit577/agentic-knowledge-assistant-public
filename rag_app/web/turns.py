"""Register REST routes for creating conversations and adding and retrieving turns."""

import logging
from typing import Annotated

from fastapi import FastAPI, Request, Response
from fastapi import Path as ApiPath
from fastapi.responses import JSONResponse

from rag_app.application import (
    ApplicationBusyError,
    DemoAnswer,
    InvalidQuestionError,
    new_request_id,
)
from rag_app.conversation_models import StoredTurn
from rag_app.conversation_store import ConversationNotFoundError
from rag_app.run_stream import RunDeadlineExceededError
from rag_app.web.conversations import API_PREFIX, ConversationId
from rag_app.web.responses import _error_response, _turn_response, _web_answer
from rag_app.web.schemas import ErrorResponse, TurnCreateRequest, TurnResponse
from rag_app.web.streaming import create_turn_stream, wants_stream
from rag_app.web.turn_context import load_context_history

LOGGER = logging.getLogger(__name__)
TurnId = Annotated[str, ApiPath(pattern=r"^turn_[0-9a-f]{32}$")]

_WRITE_ERRORS = {
    400: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
    504: {"model": ErrorResponse},
}


def register_turn_routes(api: FastAPI) -> None:
    """Register versioned endpoints for creating and reading conversations and turns."""

    @api.post(
        f"{API_PREFIX}/conversations",
        response_model=TurnResponse,
        status_code=201,
        responses=_WRITE_ERRORS,
    )
    def create_conversation(
        payload: TurnCreateRequest,
        request: Request,
        response: Response,
    ):
        if wants_stream(request):
            return create_turn_stream(request, payload.question, None)
        result = _answer_and_store(request, payload.question, None)
        return _created_turn_response(result, response)

    @api.post(
        f"{API_PREFIX}/conversations/{{conversation_id}}/turns",
        response_model=TurnResponse,
        status_code=201,
        responses=_WRITE_ERRORS,
    )
    def create_turn(
        conversation_id: ConversationId,
        payload: TurnCreateRequest,
        request: Request,
        response: Response,
    ):
        if wants_stream(request):
            return create_turn_stream(request, payload.question, conversation_id)
        result = _answer_and_store(request, payload.question, conversation_id)
        return _created_turn_response(result, response)

    @api.get(
        f"{API_PREFIX}/conversations/{{conversation_id}}/turns/{{turn_id}}",
        response_model=TurnResponse,
        responses={
            404: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def get_turn(
        conversation_id: ConversationId,
        turn_id: TurnId,
        request: Request,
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
        # Convert database exceptions to a generic HTTP 500 so paths and internal errors stay private.
        try:
            turn = store.get_turn(
                conversation_id,
                turn_id,
                snapshot_id=application.snapshot.snapshot_id,
            )
        except Exception as error:  # noqa: BLE001
            LOGGER.error(
                "Turn read failed request_id=%s type=%s",
                request_id,
                type(error).__name__,
            )
            return _error_response(
                500,
                "internal_error",
                "Could not load conversation history.",
                request_id,
            )
        if turn is None:
            return _error_response(
                404,
                "turn_not_found",
                "Conversation turn not found.",
                request_id,
            )
        return _turn_response(turn)


def _answer_and_store(
    request: Request,
    question: str,
    conversation_id: str | None,
) -> tuple[DemoAnswer, StoredTurn] | JSONResponse:
    request_id = new_request_id()
    application = request.app.state.application
    store = request.app.state.conversation_store
    if application is None or store is None:
        return _error_response(
            503,
            "service_unavailable",
            "The assistant is not ready. Try again later.",
            request_id,
        )
    try:
        history = load_context_history(
            store,
            conversation_id,
            application.snapshot.snapshot_id,
        )
        answer = application.answer(
            question,
            request_id=request_id,
            history=history,
        )
        answer = _web_answer(answer)
        return answer, store.append_turn(conversation_id, question, answer)
    except InvalidQuestionError:
        return _error_response(
            400,
            "invalid_request",
            "Check your question and try again.",
            request_id,
        )
    except ConversationNotFoundError:
        return _error_response(
            404,
            "conversation_not_found",
            "Conversation not found.",
            request_id,
        )
    except ApplicationBusyError:
        return _error_response(
            409,
            "busy",
            "Wait for the current question to finish, then try again.",
            request_id,
        )
    except RunDeadlineExceededError:
        return _error_response(
            504,
            "timeout",
            "The request timed out. Narrow your question and try again.",
            request_id,
        )
    except Exception as error:  # noqa: BLE001
        # Keep provider exception messages and local paths out of HTTP responses.
        LOGGER.error(
            "RAG request failed request_id=%s type=%s",
            request_id,
            type(error).__name__,
        )
        return _error_response(
            500,
            "internal_error",
            "Could not generate an answer. Try again later.",
            request_id,
        )


def _created_turn_response(
    result: tuple[DemoAnswer, StoredTurn] | JSONResponse,
    response: Response,
) -> TurnResponse | JSONResponse:
    if isinstance(result, JSONResponse):
        return result
    answer, turn = result
    response.headers["Location"] = (
        f"{API_PREFIX}/conversations/{turn.conversation_id}/turns/{turn.turn_id}"
    )
    return _turn_response(turn, answer)
