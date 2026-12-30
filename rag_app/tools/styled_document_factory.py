"""Expose formatted document inspection as LangChain tools with fixed inputs."""

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.styled_document_common import _tool_result
from rag_app.tools.styled_document_models import (
    AnalyzePdfInput,
    DocxStyleInput,
    InspectDocumentInput,
    ListDocumentsInput,
    PptxStyleInput,
    SearchDocumentInput,
)

# Keep framework integration separate so document analysis can be tested in isolation.


def create_styled_document_tools(
    toolkit,
) -> list[BaseTool]:
    """Return tools restricted to formatted documents in the fixed snapshot."""

    def list_styled_documents(
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """List snapshot DOCX, PPTX and PDF files by opaque ID."""

        return _tool_result(
            lambda: toolkit.list_documents(
                name_contains,
                extensions,
                collection,
                role,
                limit,
            )
        )

    def inspect_styled_document(file_id: str) -> dict:
        """Check document type, page structure and formatting color counts."""

        return _tool_result(lambda: toolkit.inspect_document(file_id))

    def search_styled_document_text(
        query: str,
        file_ids: list[str],
        limit: int,
    ) -> dict:
        """Find text snippets with locations in a file selected by ID."""

        return _tool_result(lambda: toolkit.search_text(query, file_ids, limit))

    def extract_docx_styled_text(
        file_ids: list[str],
        highlight_color: str,
        font_color: str,
        bold: str,
        italic: str,
        underline: str,
        limit: int,
    ) -> dict:
        """Return consecutive matching DOCX runs with locators."""

        return _tool_result(
            lambda: toolkit.extract_docx_styles(
                file_ids,
                highlight_color,
                font_color,
                bold,
                italic,
                underline,
                limit,
            )
        )

    def extract_pptx_styled_text(
        file_id: str,
        slide_numbers: list[int],
        font_color: str,
        fill_color: str,
        bold: str,
        italic: str,
        underline: str,
        limit: int,
    ) -> dict:
        """Return PPTX runs matching text color, background color and formatting with their locations."""

        return _tool_result(
            lambda: toolkit.extract_pptx_styles(
                file_id,
                slide_numbers,
                font_color,
                fill_color,
                bold,
                italic,
                underline,
                limit,
            )
        )

    def analyze_pdf_page_images(file_id: str) -> dict:
        """Shortlist image pages, compare them at high resolution and read the selected page."""

        return _tool_result(lambda: toolkit.analyze_pdf(file_id))

    return [
        StructuredTool.from_function(
            func=list_styled_documents,
            name="list_styled_documents",
            description=(
                "調査の最初に必ず使用する。WorkspaceのDOCX・PPTX・PDFを"
                "title・拡張子・collection・roleで列挙し、document IDを返す。"
            ),
            args_schema=ListDocumentsInput,
        ),
        StructuredTool.from_function(
            func=inspect_styled_document,
            name="inspect_styled_document",
            description=(
                "文書のparagraph・slide・page構造と、書式・画像の有無を確認する。"
            ),
            args_schema=InspectDocumentInput,
        ),
        StructuredTool.from_function(
            func=search_styled_document_text,
            name="search_styled_document_text",
            description=(
                "候補文書の抽出可能な本文を固有語で検索し、位置付きsnippetを返す。"
            ),
            args_schema=SearchDocumentInput,
        ),
        StructuredTool.from_function(
            func=extract_docx_styled_text,
            name="extract_docx_styled_text",
            description=(
                "DOCXのhighlight、文字色、太字、italic、下線に一致する"
                "連続text runを取得する。"
            ),
            args_schema=DocxStyleInput,
        ),
        StructuredTool.from_function(
            func=extract_pptx_styled_text,
            name="extract_pptx_styled_text",
            description=(
                "PPTXのslideを限定し、文字色・shape背景色・書式に一致する"
                "text runを取得する。"
            ),
            args_schema=PptxStyleInput,
        ),
        StructuredTool.from_function(
            func=analyze_pdf_page_images,
            name="analyze_pdf_page_images",
            description=(
                "本文検索で根拠が得られず画像pageがあるPDFに使う。全画像pageの"
                "低解像度索引から最大3候補を選び、高解像度比較後の1 pageを読む。"
            ),
            args_schema=AnalyzePdfInput,
        ),
    ]
