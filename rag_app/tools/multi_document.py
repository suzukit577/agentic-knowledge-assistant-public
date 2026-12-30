"""Expose comparisons and numeric calculations across documents."""

from rag_app.tools.multi_document_discovery import MultiDocumentDiscoveryMixin
from rag_app.tools.multi_document_factory import create_multi_document_tools
from rag_app.tools.multi_document_facts import MultiDocumentFactsMixin
from rag_app.tools.multi_document_models import (
    CalculateDifferenceInput,
    CompareDocumentsInput,
    ListMultiDocumentsInput,
    MultiDocumentRecord,
    NumericFact,
    SearchFactsInput,
)
from rag_app.tools.multi_document_versions import MultiDocumentVersionMixin


class MultiDocumentToolkit(
    MultiDocumentDiscoveryMixin,
    MultiDocumentVersionMixin,
    MultiDocumentFactsMixin,
):
    """Inspect multiple snapshot documents by opaque ID."""


__all__ = [
    "CalculateDifferenceInput",
    "CompareDocumentsInput",
    "ListMultiDocumentsInput",
    "MultiDocumentRecord",
    "MultiDocumentToolkit",
    "NumericFact",
    "SearchFactsInput",
    "create_multi_document_tools",
]
