"""資料全体の発見と文書ID限定検索を提供する、read-onlyの公開窓口"""

from rag_app.tools.retrieval_core import RetrievalToolkit
from rag_app.tools.retrieval_factory import create_retrieval_tools
from rag_app.tools.retrieval_models import (
    DiscoverDocumentsInput,
    ListDocumentsInput,
    ReadDocumentSectionInput,
    SearchDocumentsInput,
)

# 実装分割後も既存import pathを公開契約として維持する
__all__ = [
    "DiscoverDocumentsInput",
    "ListDocumentsInput",
    "ReadDocumentSectionInput",
    "RetrievalToolkit",
    "SearchDocumentsInput",
    "create_retrieval_tools",
]
