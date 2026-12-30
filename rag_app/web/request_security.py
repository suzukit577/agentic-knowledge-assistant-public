"""Check Host, Origin and request size at the local HTTP boundary."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from ipaddress import ip_address
from urllib.parse import urlsplit

from starlette.responses import JSONResponse
from starlette.types import Message, Receive, Scope, Send

from rag_app.application import new_request_id

MAX_REQUEST_BODY_BYTES = 16 * 1024
DEFAULT_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class _RequestBodyTooLarge(Exception):
    """The request body exceeded its size limit, possibly during streaming."""


class LocalRequestSecurityMiddleware:
    """Restrict cross-origin access and request size for the unauthenticated local API."""

    def __init__(
        self,
        app: Callable[..., Awaitable[None]],
        *,
        allowed_hosts: frozenset[str] = DEFAULT_ALLOWED_HOSTS,
        allowed_client_names: frozenset[str] = frozenset(),
    ) -> None:
        self.app = app
        self.allowed_hosts = allowed_hosts
        self.allowed_client_names = allowed_client_names

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = _headers(scope)
        if not _is_allowed_client(scope.get("client"), self.allowed_client_names):
            await _send_error(
                send,
                403,
                "forbidden_client",
                "Only local connections are allowed.",
            )
            return
        if not _is_allowed_host(headers.get("host"), self.allowed_hosts):
            await _send_error(send, 400, "invalid_request", "Check the server address.")
            return
        if _requires_origin_check(scope) and not _is_allowed_origin(
            headers.get("origin"), self.allowed_hosts
        ):
            await _send_error(
                send,
                403,
                "forbidden_origin",
                "This page is not allowed to perform that action.",
            )
            return
        if _declared_body_too_large(headers.get("content-length")):
            await _send_too_large(send)
            return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_REQUEST_BODY_BYTES:
                    raise _RequestBodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestBodyTooLarge:
            # Reject oversized JSON with the shared error envelope before Pydantic validation.
            await _send_too_large(send)


def _headers(scope: Scope) -> dict[str, str]:
    return {
        key.decode("latin-1").lower(): value.decode("latin-1")
        for key, value in scope.get("headers", ())
    }


def _is_allowed_client(value: object, allowed_client_names: frozenset[str]) -> bool:
    if not isinstance(value, (list, tuple)) or not value:
        return False
    host = value[0]
    if host in allowed_client_names:
        return True
    if not isinstance(host, str):
        return False
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def _is_allowed_host(value: str | None, allowed_hosts: frozenset[str]) -> bool:
    if not value:
        return False
    try:
        host = urlsplit(f"//{value}").hostname
    except ValueError:
        return False
    return host in allowed_hosts


def _requires_origin_check(scope: Scope) -> bool:
    return scope.get("method") in _MUTATING_METHODS and str(
        scope.get("path", "")
    ).startswith("/api/")


def _is_allowed_origin(value: str | None, allowed_hosts: frozenset[str]) -> bool:
    # Allow CLI clients without Origin and reject cross-origin browser requests.
    if value is None:
        return True
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    return (
        parsed.scheme in {"http", "https"}
        and parsed.hostname in allowed_hosts
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
    )


def _declared_body_too_large(value: str | None) -> bool:
    if value is None:
        return False
    try:
        return int(value) > MAX_REQUEST_BODY_BYTES
    except ValueError:
        return True


async def _send_too_large(send: Send) -> None:
    await _send_error(
        send,
        413,
        "request_too_large",
        "The request is too large.",
    )


async def _send_error(
    send: Send,
    status_code: int,
    code: str,
    message: str,
) -> None:
    response = JSONResponse(
        status_code=status_code,
        content={
            "request_id": new_request_id(),
            "code": code,
            "message": message,
        },
    )
    await response({"type": "http"}, _empty_receive, send)


async def _empty_receive() -> Message:
    return {"type": "http.request", "body": b"", "more_body": False}
