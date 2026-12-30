"""Calculate with numbers from one document using the permitted operations."""

from rag_app.agents.runtime import AgentAnswer, run_tool_agent
from rag_app.answer_style import AnswerFormat
from rag_app.evidence_store import evidence_observations
from rag_app.tools.document_calculation import (
    DocumentCalculationToolkit,
    create_document_calculation_tools,
)
from rag_app.workspace_models import DocumentWorkspaceSnapshot

DOCUMENT_CALCULATION_AGENT_PROMPT = """
あなたはworkspace内の1文書から数値factを取得し、決定的に計算する
read-onlyエージェントです。

# 手順
1. list_calculation_documentsで候補を列挙し、必要な文書を1件に絞る。
2. inspect_question_valuesで質問に明記された比率・割合のvalue IDを確認する。
3. search_document_numeric_factsで必要なlabelだけを検索する。
4. 発行済みvalue IDだけをcalculate_document_valuesに渡す。
5. 計算toolの決定的answerを最終answerに使う。

# 制約
- 列挙結果のdocument IDだけを使い、pathや任意数値を生成しない。
- 単位または根拠が曖昧なら「わかりません」とする。
- モデル自身で暗算せず、任意式やcodeを実行しない。
- 明示された資料条件を全候補から列挙し、coverage_complete=trueで0件なら「該当なし」とする。

# 最終出力
{"answer":"計算toolのanswer","reason":"title、locator、value ID、計算step"}
""".strip()


def answer_document_calculation_question(
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    model,
    answer_format: AnswerFormat | None = None,
) -> AgentAnswer | None:
    """Return a calculation candidate from a formatted document in the snapshot."""

    toolkit = DocumentCalculationToolkit(snapshot, question)
    if not toolkit.documents.records:
        return None
    queries = "\n".join(f"- {query}" for query in search_queries) or f"- {question}"
    candidate = run_tool_agent(
        question=f"# 質問\n{question}\n\n# 検索候補query\n{queries}",
        model=model,
        tools=create_document_calculation_tools(toolkit),
        system_prompt=DOCUMENT_CALCULATION_AGENT_PROMPT,
        evidence_tool_names={
            "list_calculation_documents",
            "calculate_document_values",
        },
        max_steps=8,
        answer_format=answer_format,
    )
    return _prefer_deterministic_calculation_answer(candidate)


def _prefer_deterministic_calculation_answer(
    candidate: AgentAnswer | None,
) -> AgentAnswer | None:
    """Prefer the decimal tool's final answer over a model paraphrase."""

    if candidate is None:
        return None
    results = [
        result
        for result in evidence_observations(candidate.evidence)
        if isinstance(result, dict)
        and result.get("ok") is True
        and result.get("operation") == "document_calculation"
        and result.get("answer_is_deterministic") is True
        and isinstance(result.get("answer"), str)
    ]
    if len(results) != 1:
        return candidate
    return AgentAnswer(
        answer=results[0]["answer"],
        reason=candidate.reason,
        evidence=candidate.evidence,
    )
