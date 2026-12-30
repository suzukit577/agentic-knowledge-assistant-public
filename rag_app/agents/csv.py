"""Analyze registered CSV files with read-only tools."""

import re
import unicodedata

from rag_app.agents.runtime import AgentAnswer, run_tool_agent
from rag_app.answer_style import AnswerFormat
from rag_app.evidence_store import (
    evidence_observations,
    replace_evidence_observation,
)
from rag_app.tools.csv import create_csv_tools, create_csv_workspace
from rag_app.workspace_models import DocumentWorkspaceSnapshot

CSV_AGENT_PROMPT = """
あなたはworkspace内のCSVを分析するread-onlyエージェントです。

# 手順
1. 内容を尋ねる質問では、最初にdiscover_csv_documentsで関連CSVを探す。
2. 資料名が明示された場合だけlist_csv_documentsで候補を列挙する。
3. inspect_csvで列名・dtype・行数を確認する。
4. 表記が不明なfilter値だけをget_distinct_valuesで確認する。
5. 集計はaggregate_csv、最近傍行はfind_nearest_rows、groupの極値は
   find_group_extremeを使う。

# 制約
- list_csv_documentsが返したdocument IDだけを使い、pathを推測しない。
- 任意のPython、pandas式、SQLを実行しない。
- 数値はtoolの決定結果を使い、モデル自身で再計算しない。
- 明示された資料名を全CSVから列挙し、coverage_complete=trueで0件なら「該当なし」とする。
- 文書候補や列が曖昧、tool error、結果打ち切りなら「わかりません」とする。

# 最終出力
{"answer":"回答","reason":"title、filter、計算結果"}
""".strip()


def answer_csv_question(
    question: str,
    search_queries: tuple[str, ...],
    snapshot: DocumentWorkspaceSnapshot,
    model,
    vector_store=None,
    answer_format: AnswerFormat | None = None,
) -> AgentAnswer | None:
    """Select a CSV by snapshot ID and return a candidate aggregate answer."""

    workspace_toolkit = create_csv_workspace(snapshot, vector_store)
    if not workspace_toolkit.records:
        return None
    queries = "\n".join(f"- {query}" for query in search_queries) or f"- {question}"
    candidate = run_tool_agent(
        question=f"# 質問\n{question}\n\n# 検索候補query\n{queries}",
        model=model,
        tools=create_csv_tools(workspace_toolkit),
        system_prompt=CSV_AGENT_PROMPT,
        evidence_tool_names={
            "discover_csv_documents",
            "list_csv_documents",
            "aggregate_csv",
            "find_nearest_rows",
            "find_group_extreme",
        },
        max_steps=8,
        answer_format=answer_format,
    )
    return _prefer_deterministic_group_extreme_answer(question, candidate)


def _prefer_deterministic_group_extreme_answer(
    question: str,
    candidate: AgentAnswer | None,
) -> AgentAnswer | None:
    """Preserve a unique group extreme without asking the model to recompute it."""

    if candidate is None:
        return None
    deterministic_results = [
        result
        for result in evidence_observations(candidate.evidence)
        if isinstance(result, dict)
        and result.get("ok") is True
        and result.get("status") == "unique"
        and result.get("answer_is_deterministic") is True
        and isinstance(result.get("answer"), str)
    ]
    if len(deterministic_results) != 1:
        return candidate

    deterministic_result = deterministic_results[0]
    selected_answer = deterministic_result["answer"]
    normalized_question = unicodedata.normalize("NFKC", question)
    unit_match = re.search(r"何(歳|日|月|年|時|件)", normalized_question)
    if unit_match and not selected_answer.endswith(unit_match.group(1)):
        selected_answer = f"{selected_answer}{unit_match.group(1)}"

    normalized_result = dict(deterministic_result)
    if selected_answer != deterministic_result["answer"]:
        normalized_result["group_answer"] = deterministic_result["answer"]
        normalized_result["answer"] = selected_answer
    return AgentAnswer(
        answer=selected_answer,
        reason=candidate.reason,
        evidence=replace_evidence_observation(
            candidate.evidence,
            deterministic_result,
            normalized_result,
        ),
    )
