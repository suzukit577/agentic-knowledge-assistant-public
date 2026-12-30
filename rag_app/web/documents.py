"""Register the catalog API with public fields only."""

import logging
from typing import Annotated

from fastapi import FastAPI, Query, Request

from rag_app.application import new_request_id
from rag_app.web.responses import _document_response, _error_response
from rag_app.web.schemas import DocumentListResponse, ErrorResponse

LOGGER = logging.getLogger(__name__)
API_PREFIX = "/api/v1"


def register_document_routes(api: FastAPI) -> None:
    """Return document metadata without source text or paths."""

    @api.get(
        f"{API_PREFIX}/documents",
        response_model=DocumentListResponse,
        responses={
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def list_documents(
        request: Request,
        q: Annotated[str, Query(max_length=200)] = "",
        collection: Annotated[str, Query(max_length=200)] = "",
        role: Annotated[str, Query(max_length=200)] = "",
        limit: Annotated[int, Query(ge=1, le=100)] = 100,
        offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    ):
        request_id = new_request_id()
        catalog = request.app.state.document_catalog
        if catalog is None:
            return _error_response(
                503,
                "service_unavailable",
                "The document catalog is not ready.",
                request_id,
            )
        # Use fixed HTTP errors because catalog exceptions can reveal file information.
        try:
            page = catalog.list_documents(
                query=q,
                collection=collection,
                role=role,
                limit=limit,
                offset=offset,
            )
        except Exception as error:  # noqa: BLE001
            LOGGER.error(
                "Document catalog read failed request_id=%s type=%s",
                request_id,
                type(error).__name__,
            )
            return _error_response(
                500,
                "internal_error",
                "Could not load the document catalog.",
                request_id,
            )
        return DocumentListResponse(
            items=[_document_response(item) for item in page.items],
            total=page.total,
            limit=page.limit,
            offset=page.offset,
            collections=list(catalog.collections),
        )
