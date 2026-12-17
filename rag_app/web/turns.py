"""会話作成、発言追加、発言取得のREST APIを登録する"""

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
from rag_app.web.responses import _error_response, _turn_response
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
    """会話と配下turnを作成・取得するversion付きAPIを登録する"""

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
                "会話履歴の準備が完了していません。",
                request_id,
            )
        # DB固有の例外やpathをHTTPへ漏らさないため、このadapterで安全な500へ閉じる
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
                "会話履歴を取得できませんでした。",
                request_id,
            )
        if turn is None:
            return _error_response(
                404,
                "turn_not_found",
                "指定されたturnが見つかりません。",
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
            "RAGの準備が完了していません。",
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
        return answer, store.append_turn(conversation_id, question, answer)
    except InvalidQuestionError:
        return _error_response(
            400,
            "invalid_request",
            "質問の入力内容を確認してください。",
            request_id,
        )
    except ConversationNotFoundError:
        return _error_response(
            404,
            "conversation_not_found",
            "指定された会話が見つかりません。",
            request_id,
        )
    except ApplicationBusyError:
        return _error_response(
            409,
            "busy",
            "別の質問を処理中です。完了後にもう一度お試しください。",
            request_id,
        )
    except RunDeadlineExceededError:
        return _error_response(
            504,
            "timeout",
            "回答処理が時間上限に達しました。質問を絞って再度お試しください。",
            request_id,
        )
    except Exception as error:  # noqa: BLE001
        # providerの例外本文やローカルpathをHTTP responseへ含めない
        LOGGER.error(
            "RAG request failed request_id=%s type=%s",
            request_id,
            type(error).__name__,
        )
        return _error_response(
            500,
            "internal_error",
            "回答処理に失敗しました。時間をおいて再度お試しください。",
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
