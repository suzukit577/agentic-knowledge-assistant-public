"""Serve the local application over HTTP with FastAPI."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles

from rag_app.application import RagApplication, new_request_id
from rag_app.application_factory import build_rag_application
from rag_app.conversation_store import ConversationStore, create_conversation_store
from rag_app.document_catalog import DocumentCatalog
from rag_app.settings import ROOT
from rag_app.web.conversations import register_conversation_routes
from rag_app.web.documents import register_document_routes
from rag_app.web.request_security import LocalRequestSecurityMiddleware
from rag_app.web.responses import _error_response
from rag_app.web.schemas import ErrorResponse, HealthResponse
from rag_app.web.turns import register_turn_routes
from rag_app.workspace_file_support import count_stale_documents

LOGGER = logging.getLogger(__name__)


def create_app(
    application: RagApplication | None = None,
    *,
    conversation_store: ConversationStore | None = None,
    document_catalog: DocumentCatalog | None = None,
    frontend_dir: Path | None = None,
    allowed_hosts: frozenset[str] | None = None,
    allowed_client_names: frozenset[str] = frozenset(),
) -> FastAPI:
    """Build a FastAPI app with an injectable application instance."""

    @asynccontextmanager
    async def lifespan(api: FastAPI):
        if api.state.application is None:
            try:
                # Create the model and index once at process startup.
                api.state.application = build_rag_application()
            except Exception as error:  # noqa: BLE001
                LOGGER.error("RAG application startup failed: %s", type(error).__name__)
        if api.state.document_catalog is None and api.state.application is not None:
            # Build the catalog from the same snapshot as answers and the index without another scan.
            api.state.document_catalog = api.state.application.catalog
        if api.state.conversation_store is None:
            try:
                store = create_conversation_store()
                store.initialize()
                api.state.conversation_store = store
            except Exception as error:  # noqa: BLE001
                LOGGER.error(
                    "Conversation store startup failed: %s", type(error).__name__
                )
        else:
            try:
                api.state.conversation_store.initialize()
            except Exception as error:  # noqa: BLE001
                LOGGER.error(
                    "Conversation store startup failed: %s", type(error).__name__
                )
                api.state.conversation_store = None
        yield

    api = FastAPI(
        title="Agentic Knowledge Assistant",
        version="0.2.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    middleware_options = {"allowed_client_names": allowed_client_names}
    if allowed_hosts is not None:
        middleware_options["allowed_hosts"] = allowed_hosts
    api.add_middleware(LocalRequestSecurityMiddleware, **middleware_options)
    api.state.application = application
    api.state.conversation_store = conversation_store
    api.state.document_catalog = document_catalog

    @api.middleware("http")
    async def disable_history_caching(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/v1/"):
            # Keep business questions, answers and filenames out of browser and proxy caches.
            response.headers["Cache-Control"] = "no-store"
        return response

    @api.exception_handler(RequestValidationError)
    async def invalid_request_handler(
        _request: Request, _error: RequestValidationError
    ):
        return _error_response(
            400, "invalid_request", "Check your input and try again.", new_request_id()
        )

    @api.get(
        "/api/health",
        response_model=HealthResponse,
        responses={503: {"model": ErrorResponse}},
    )
    def health(request: Request):
        current = request.app.state.application
        store = request.app.state.conversation_store
        catalog = request.app.state.document_catalog
        if current is None or store is None or catalog is None:
            return _error_response(
                503,
                "service_unavailable",
                "The service is not ready. Check the server setup and try again.",
                new_request_id(),
            )
        return HealthResponse(
            status="ready",
            model=current.model_name,
            snapshot_id=current.snapshot.snapshot_id,
            index_fingerprint=current.index_fingerprint,
            document_count=len(current.snapshot.documents),
            stale_document_count=count_stale_documents(current.snapshot),
            answer_timeout_seconds=current.max_run_seconds,
        )

    register_turn_routes(api)
    register_document_routes(api)
    register_conversation_routes(api)

    static_dir = frontend_dir or ROOT / "frontend" / "dist"
    if (static_dir / "index.html").is_file():
        # Register API routes before mounting the SPA at the root.
        api.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
    return api


app = create_app()
