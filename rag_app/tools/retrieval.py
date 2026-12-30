"""Expose read-only discovery across the corpus and search scoped by document ID."""

from rag_app.tools.retrieval_core import RetrievalToolkit
from rag_app.tools.retrieval_factory import create_retrieval_tools
from rag_app.tools.retrieval_models import (
    DiscoverDocumentsInput,
    ListDocumentsInput,
    ReadDocumentSectionInput,
    SearchDocumentsInput,
)

# Preserve existing public import paths across implementation changes.
__all__ = [
    "DiscoverDocumentsInput",
    "ListDocumentsInput",
    "ReadDocumentSectionInput",
    "RetrievalToolkit",
    "SearchDocumentsInput",
    "create_retrieval_tools",
]
