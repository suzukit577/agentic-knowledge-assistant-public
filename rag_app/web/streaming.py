"""Stream created turns as sanitized NDJSON events."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from threading import Thread

from fastapi import Request
from fastapi.responses import JSONResponse, StreamingResponse

from rag_app.application import (
    ApplicationBusyError,
    InvalidQuestionError,
    new_request_id,
)
from rag_app.conversation_store import ConversationNotFoundError
from rag_app.run_event_projection import TraceEventPublisher
from rag_app.run_events import MAX_PUBLIC_ANSWER_DELTAS, PublicEventBuilder
from rag_app.run_stream import (
    RunCancelledError,
    RunDeadlineExceededError,
    RunEventChannel,
)
from rag_app.web.responses import _error_response, _turn_response, _web_answer
from rag_app.web.turn_context import load_context_history

LOGGER = logging.getLogger(__name__)
STREAM_MEDIA_TYPE = "application/x-ndjson"


def wants_stream(request: Request) -> bool:
    """Stream only when the client explicitly requests NDJSON."""

    return STREAM_MEDIA_TYPE in request.headers.get("accept", "").casefold()


def create_turn_stream(
    request: Request,
    question: str,
    conversation_id: str | None,
) -> StreamingResponse | JSONResponse:
    """Resolve failures before sending HTTP headers and connect the worker to the stream."""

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
        reservation = application.reserve_answer(
            question,
            request_id=request_id,
            history=history,
        )
    except InvalidQuestionError:
        return _error_response(
            400, "invalid_request", "Check your question and try again.", request_id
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

    channel = RunEventChannel()
    builder = PublicEventBuilder(request_id)
    accepted = builder.accepted(conversation_id)
    channel.publish(accepted.as_dict())

    worker = Thread(
        target=_run_and_store,
        args=(reservation, store, conversation_id, application, channel, builder),
        daemon=True,
        name=f"rag-stream-{request_id[-8:]}",
    )
    worker.start()
    return StreamingResponse(
        iter_ndjson(channel),
        status_code=201,
        media_type=STREAM_MEDIA_TYPE,
        headers={"Cache-Control": "no-store"},
    )


def _run_and_store(
    reservation,
    store,
    conversation_id: str | None,
    application,
    channel: RunEventChannel,
    builder: PublicEventBuilder,
) -> None:
    publisher = TraceEventPublisher(builder, application.snapshot, channel.publish)
    try:
        answer = reservation.execute(
            on_trace=publisher,
            cancellation=channel.token,
        )
        answer = _web_answer(answer)
        for delta in split_answer(answer.answer):
            channel.token.raise_if_cancelled()
            event = builder.answer_delta(delta)
            channel.publish(event.as_dict())
        channel.token.raise_if_cancelled()
        turn = store.append_turn(conversation_id, reservation.question, answer)
        response = _turn_response(turn, answer)
        resource_url = (
            f"/api/v1/conversations/{turn.conversation_id}/turns/{turn.turn_id}"
        )
        channel.publish(
            builder.completed(response.model_dump(mode="json"), resource_url).as_dict()
        )
    except RunCancelledError:
        # Skip queueing a terminal event after the receiver disconnects.
        if not channel.token.cancelled:
            channel.publish(
                builder.failed("cancelled", "Search stopped.", True).as_dict()
            )
    except RunDeadlineExceededError:
        if not channel.token.cancelled:
            channel.publish(
                builder.failed(
                    "timeout",
                    "The request timed out. Narrow your question and try again.",
                    True,
                ).as_dict()
            )
    except ConversationNotFoundError:
        channel.publish(
            builder.failed(
                "internal_error", "Could not save the conversation.", True
            ).as_dict()
        )
    except Exception as error:  # noqa: BLE001
        LOGGER.error(
            "Streaming RAG failed request_id=%s type=%s",
            reservation.request_id,
            type(error).__name__,
        )
        if not channel.token.cancelled:
            channel.publish(
                builder.failed(
                    "internal_error",
                    "Could not generate an answer. Try again later.",
                    True,
                ).as_dict()
            )
    finally:
        reservation.close()
        channel.close()


def iter_ndjson(channel: RunEventChannel) -> Iterator[bytes]:
    """End each JSON object with LF regardless of HTTP chunk boundaries."""

    try:
        for event in channel:
            yield encode_event(event)
    finally:
        # After disconnection, stop the worker at the next safe boundary before saving.
        channel.cancel()


def encode_event(event: dict[str, object]) -> bytes:
    return (
        json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode()


def split_answer(
    answer: str,
    max_chars: int = 24,
    max_deltas: int = MAX_PUBLIC_ANSWER_DELTAS,
) -> tuple[str, ...]:
    """Split verified text into joinable deltas, preferring meaningful boundaries."""

    if max_chars < 1 or max_deltas < 1:
        raise ValueError("answer delta limits must be positive")
    # Bound answer events for long responses so progress logs cannot crowd out the answer.
    chunk_size = max(max_chars, (len(answer) + max_deltas - 1) // max_deltas)
    chunks: list[str] = []
    for segment in re.split(r"(?<=[。！？\n])", answer):
        while len(segment) > chunk_size:
            chunks.append(segment[:chunk_size])
            segment = segment[chunk_size:]
        if segment:
            chunks.append(segment)
    if len(chunks) > max_deltas:
        # Respect the event limit even with frequent sentence breaks and keep text and order intact.
        joined = "".join(chunks)
        chunk_size = (len(joined) + max_deltas - 1) // max_deltas
        chunks = [
            joined[index : index + chunk_size]
            for index in range(0, len(joined), chunk_size)
        ]
    return tuple(chunks) or (answer,)
