"""複数文書の比較と数値計算をまとめる公開窓口"""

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
    """Snapshot内の複数文書をopaque ID経由で調査する"""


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
