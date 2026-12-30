"""Compare documents and compute differences using read-only tools."""

from rag_app.agents.runtime import AgentAnswer, run_tool_agent
from rag_app.answer_style import AnswerFormat
from rag_app.evidence_store import evidence_observations
from rag_app.tools.multi_document import (
    MultiDocumentToolkit,
    create_multi_document_tools,
)
from rag_app.workspace_models import DocumentWorkspaceSnapshot

MULTI_DOCUMENT_AGENT_PROMPT = """
あなたはworkspace内の複数文書を調査するread-onlyエージェントです。

# 手順
1. list_multi_documentsで候補のtitle・形式・collection・roleを確認する。
2. 本文比較は同じ形式の2文書をcompare_documentsへ渡す。
3. 数値差分はsearch_multi_document_factsでfact IDを発行し、
   calculate_fact_differenceへ渡す。

# 制約
- list結果のdocument IDだけを使い、pathを生成・推測しない。
- folder名から版、所属、機密区分を推測しない。
- 候補が曖昧、tool error、結果打ち切りなら「わかりません」とする。
- 決定的answerはモデルで再計算せずそのまま使う。

# 最終出力
{"answer":"回答","reason":"title、locator、実行tool"}
""".strip()


def answer_multi_document_question(
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    model,
    answer_format: AnswerFormat | None = None,
) -> AgentAnswer | None:
    """Return a candidate based on multiple documents in the snapshot."""

    toolkit = MultiDocumentToolkit(snapshot)
    if len(toolkit.records) < 2:
        return None
    queries = "\n".join(f"- {query}" for query in search_queries) or f"- {question}"
    candidate = run_tool_agent(
        question=f"# 質問\n{question}\n\n# 検索候補query\n{queries}",
        model=model,
        tools=create_multi_document_tools(toolkit),
        system_prompt=MULTI_DOCUMENT_AGENT_PROMPT,
        evidence_tool_names={
            "list_multi_documents",
            "compare_documents",
            "calculate_fact_difference",
        },
        max_steps=8,
        answer_format=answer_format,
    )
    return _prefer_deterministic_answer(candidate)


def _prefer_deterministic_answer(candidate: AgentAnswer | None) -> AgentAnswer | None:
    """Use the comparison tool's final answer without asking the model to recalculate."""

    if candidate is None:
        return None
    results = [
        result
        for result in evidence_observations(candidate.evidence)
        if isinstance(result, dict)
        and result.get("ok") is True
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
