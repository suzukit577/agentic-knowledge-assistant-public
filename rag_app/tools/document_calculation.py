"""Expose read-only calculations on values from one document."""

from rag_app.tools.document_calculation_compute import DocumentValueCalculationMixin
from rag_app.tools.document_calculation_documents import DocumentFactMixin
from rag_app.tools.document_calculation_factory import create_document_calculation_tools
from rag_app.tools.document_calculation_models import (
    CalculateDocumentValuesInput,
    CalculationStep,
    CalculationValue,
    EmptyInput,
    ListCalculationDocumentsInput,
    SearchDocumentFactsInput,
)


# Retain public imports and separate document discovery from arithmetic.
class DocumentCalculationToolkit(
    DocumentFactMixin,
    DocumentValueCalculationMixin,
):
    """Restrict calculations to the question and one selected document."""


__all__ = [
    "CalculateDocumentValuesInput",
    "CalculationStep",
    "CalculationValue",
    "DocumentCalculationToolkit",
    "EmptyInput",
    "ListCalculationDocumentsInput",
    "SearchDocumentFactsInput",
    "create_document_calculation_tools",
]
