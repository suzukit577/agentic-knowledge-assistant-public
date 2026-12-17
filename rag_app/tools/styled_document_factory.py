"""書式付き文書の調査を、入力形式が固定されたLangChainツールとして公開する"""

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

# toolkitと外部frameworkの接着を分離し、文書解析を単体testしやすくする


def create_styled_document_tools(
    toolkit,
) -> list[BaseTool]:
    """固定済みsnapshotのstyled documentだけを扱うtool群を返す"""

    def list_styled_documents(
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """Snapshot内のDOCX・PPTX・PDFを列挙してopaque IDを返す"""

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
        """文書形式、ページ等の構造と書式色の件数を確認する"""

        return _tool_result(lambda: toolkit.inspect_document(file_id))

    def search_styled_document_text(
        query: str,
        file_ids: list[str],
        limit: int,
    ) -> dict:
        """指定file IDの本文から位置付きsnippetを検索する"""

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
        """DOCXから指定書式に一致する連続runをlocator付きで返す"""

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
        """PPTXから文字色・背景色・書式に一致するrunを位置付きで返す"""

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
        """画像pageを候補抽出・高解像度比較・選択page読取の順で調べる"""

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
