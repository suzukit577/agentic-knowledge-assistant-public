"""DOCX、PPTX、PDFを読み取り専用で調べる機能の公開窓口"""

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


# 既存import pathはfacadeとして維持し、利用側の変更を不要にする
class StyledDocumentToolkit(
    StyledDocumentDiscoveryMixin,
    StyledDocumentContentMixin,
    StyledDocumentStyleMixin,
):
    """Snapshot内の書式付き文書をopaque ID経由で調べるtoolkit"""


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
