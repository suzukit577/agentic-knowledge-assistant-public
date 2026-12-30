"""Coordinate text, formatting and image inspection for DOCX, PPTX and PDF files."""

from rag_app.agents.runtime import AgentAnswer, run_tool_agent
from rag_app.answer_style import AnswerFormat
from rag_app.tools.styled_document import (
    StyledDocumentToolkit,
    create_styled_document_tools,
)
from rag_app.tools.vision import PdfPageVisionAnalyzer
from rag_app.workspace_models import DocumentWorkspaceSnapshot

STYLED_DOCUMENT_AGENT_PROMPT = """
あなたはworkspace内の書式付き文書を調査するread-onlyエージェントです。

# 手順
1. list_styled_documentsで候補を列挙する。
2. 本文質問はsearch_styled_document_text、構造確認はinspect_styled_documentを使う。
3. 書式質問はDOCX/PPTXの対応toolを使い、質問にない条件はanyにする。
4. PDF本文で根拠がなく画像pageがある場合だけanalyze_pdf_page_imagesを使う。

# 制約
- 列挙結果のdocument IDだけを使い、pathを推測しない。
- 外部Web、任意code、文書更新、マクロ実行を行わない。
- 候補が曖昧、tool error、結果打切りなら「わかりません」とする。
- toolが返した画像回答や書式文字列を根拠外に言い換えない。

# 最終出力
{"answer":"回答","reason":"titleとparagraph・slide・page等のlocator"}
""".strip()


def answer_styled_document_question(
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    model,
    answer_format: AnswerFormat | None = None,
) -> AgentAnswer | None:
    """Inspect formatted documents in the snapshot using tools specific to each format."""

    # Pass only PDF paths that the toolkit resolves from IDs to the vision callback.
    analyzer = PdfPageVisionAnalyzer(model, question)
    toolkit = StyledDocumentToolkit(snapshot, pdf_analyzer=analyzer.analyze)
    if not toolkit.records:
        return None
    queries = "\n".join(f"- {query}" for query in search_queries) or f"- {question}"
    return run_tool_agent(
        question=f"# 質問\n{question}\n\n# 検索候補query\n{queries}",
        model=model,
        tools=create_styled_document_tools(toolkit),
        system_prompt=STYLED_DOCUMENT_AGENT_PROMPT,
        evidence_tool_names={
            "list_styled_documents",
            "search_styled_document_text",
            "extract_docx_styled_text",
            "extract_pptx_styled_text",
            "analyze_pdf_page_images",
        },
        answer_format=answer_format,
    )
