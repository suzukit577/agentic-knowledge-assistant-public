"""Inspect notebooks and saved images without running code."""

from rag_app.agents.runtime import AgentAnswer, run_tool_agent
from rag_app.answer_style import AnswerFormat
from rag_app.tools.notebook import NotebookToolkit, create_notebook_tools
from rag_app.tools.vision import AnalysisImageAnalyzer
from rag_app.workspace_models import DocumentWorkspaceSnapshot

NOTEBOOK_AGENT_PROMPT = """
あなたはNotebook・画像のread-only調査エージェントです。

# 手順
1. list_analysis_artifactsで候補を列挙する。
2. Notebookはinspect_notebookまたはsearch_notebook_cellsで、cell sourceと
   保存済みoutputだけを確認する。codeは実行しない。
3. 画像内容が必要な場合は対象を1件に絞ってanalyze_analysis_imageを使う。

# 制約
- 列挙結果のartifact IDだけを使い、pathを推測しない。
- Notebook code、shell、macroを実行しない。
- 未実行codeから結果を推測しない。
- 候補が曖昧、tool error、結果打切りなら「わかりません」とする。

# 最終出力
{"answer":"回答","reason":"title、cell番号または画像locator"}
""".strip()


def answer_notebook_question(
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    model,
    answer_format: AnswerFormat | None = None,
) -> AgentAnswer | None:
    """Inspect notebooks and images in the snapshot with bounded tools."""

    analyzer = AnalysisImageAnalyzer(model, question)
    toolkit = NotebookToolkit(snapshot, image_analyzer=analyzer.analyze)
    if not toolkit.notebooks and not toolkit.images:
        return None
    queries = "\n".join(f"- {query}" for query in search_queries) or f"- {question}"
    return run_tool_agent(
        question=f"# 質問\n{question}\n\n# 検索候補query\n{queries}",
        model=model,
        tools=create_notebook_tools(toolkit),
        system_prompt=NOTEBOOK_AGENT_PROMPT,
        evidence_tool_names={
            "list_analysis_artifacts",
            "search_notebook_cells",
            "analyze_analysis_image",
        },
        answer_format=answer_format,
    )
