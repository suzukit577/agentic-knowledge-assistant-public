"""Inspect spreadsheets using read-only tools."""

from rag_app.agents.runtime import AgentAnswer, run_tool_agent
from rag_app.agents.spreadsheet_answer import prefer_spreadsheet_answer
from rag_app.answer_style import AnswerFormat
from rag_app.tools.spreadsheet import SpreadsheetToolkit, create_spreadsheet_tools
from rag_app.workspace_models import DocumentWorkspaceSnapshot

SPREADSHEET_AGENT_PROMPT = """
あなたはworkspace内のExcelを調査するread-onlyエージェントです。

# 手順
1. 内容を尋ねる質問では、最初にdiscover_spreadsheetsで関連workbookを探す。
2. 資料名が明示された場合だけlist_spreadsheetsで候補を列挙する。
3. inspect_workbookでsheet、header、filter、Pivotの構造を確認する。
4. 質問に応じてget_sheet_filters、find_pivot_extreme、
   aggregate_sheet_table、calculate_schedule_intervalのいずれかを使う。
5. 集計や日数はtoolの決定的answerをそのまま使う。

# 制約
- 列挙結果のworkbook IDとsheet IDだけを使う。
- path、Python、式、マクロを生成・実行しない。
- 候補や列が曖昧、tool error、結果打切りなら「わかりません」とする。
- モデル自身で数値や日数を計算しない。

# 最終出力
{"answer":"回答","reason":"title、sheet、cell、tool結果"}
""".strip()


def answer_spreadsheet_question(
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    model,
    vector_store=None,
    answer_format: AnswerFormat | None = None,
) -> AgentAnswer | None:
    """List snapshot workbooks and return a candidate answer about their tables."""

    toolkit = SpreadsheetToolkit(snapshot, vector_store)
    if not toolkit.records:
        return None
    queries = "\n".join(f"- {query}" for query in search_queries) or f"- {question}"
    candidate = run_tool_agent(
        question=f"# 質問\n{question}\n\n# 検索候補query\n{queries}",
        model=model,
        tools=create_spreadsheet_tools(toolkit),
        system_prompt=SPREADSHEET_AGENT_PROMPT,
        evidence_tool_names={
            "discover_spreadsheets",
            "list_spreadsheets",
            "inspect_workbook",
            "get_sheet_filters",
            "find_pivot_extreme",
            "aggregate_sheet_table",
            "calculate_schedule_interval",
        },
        max_steps=8,
        answer_format=answer_format,
    )
    return prefer_spreadsheet_answer(question, candidate)
