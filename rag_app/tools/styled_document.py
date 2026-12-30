"""Expose read-only inspection of DOCX, PPTX and PDF documents."""

from pypdf import PdfReader

from rag_app.tools.styled_document_content import StyledDocumentContentMixin
from rag_app.tools.styled_document_discovery import StyledDocumentDiscoveryMixin
from rag_app.tools.styled_document_factory import create_styled_document_tools
from rag_app.tools.styled_document_models import (
    AnalyzePdfInput,
    DocxStyleInput,
    InspectDocumentInput,
    ListDocumentsInput,
    PptxStyleInput,
    SearchDocumentInput,
    StyledDocumentRecord,
)
from rag_app.tools.styled_document_styles import StyledDocumentStyleMixin


# Preserve the existing import path as a facade so callers need no changes.
class StyledDocumentToolkit(
    StyledDocumentDiscoveryMixin,
    StyledDocumentContentMixin,
    StyledDocumentStyleMixin,
):
    """Inspect formatted snapshot documents by opaque ID."""


__all__ = [
    "AnalyzePdfInput",
    "DocxStyleInput",
    "InspectDocumentInput",
    "ListDocumentsInput",
    "PdfReader",
    "PptxStyleInput",
    "SearchDocumentInput",
    "StyledDocumentRecord",
    "StyledDocumentToolkit",
    "create_styled_document_tools",
]
