"""一つの文書から得た数値を読み取り専用で計算する機能の公開窓口"""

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


# 公開importを維持し、文書探索と演算実行を別責務へ分ける
class DocumentCalculationToolkit(
    DocumentFactMixin,
    DocumentValueCalculationMixin,
):
    """質問と一つの選択文書だけを根拠に計算するtoolkit"""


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
