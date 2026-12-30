"""Prefer answers determined by table structure to variations in model wording."""

from __future__ import annotations

from rag_app.agents.agent_output import AgentAnswer
from rag_app.evidence_store import evidence_observations

_COLUMN_QUESTION_TERMS = ("列見出し", "列があります", "列は", "カラム", "ヘッダー")


def prefer_spreadsheet_answer(
    question: str,
    candidate: AgentAnswer | None,
) -> AgentAnswer | None:
    """Use tool output directly only for column checks and deterministic aggregates."""

    if candidate is None:
        return None
    schema_answer = _column_schema_answer(question, candidate.evidence)
    if schema_answer is not None:
        # Include the derived answer as evidence so the verifier need not reinterpret model wording.
        derived = {
            "ok": True,
            "answer": schema_answer,
            "answer_is_deterministic": True,
            "derivation": "workbook_header_candidates",
        }
        return AgentAnswer(
            answer=schema_answer,
            reason="inspect_workbookのheader候補から決定的に構成",
            evidence=(*candidate.evidence, derived),
        )
    return _prefer_exact_tool_answer(candidate)


def _column_schema_answer(question: str, evidence: tuple[dict, ...]) -> str | None:
    if not any(term in question for term in _COLUMN_QUESTION_TERMS):
        return None
    inspections = [
        item
        for item in evidence_observations(evidence)
        if isinstance(item, dict)
        and item.get("ok") is True
        and isinstance(item.get("sheets"), list)
        and isinstance(item.get("title"), str)
    ]
    # When multiple workbooks match, retain the agent's answer rather than guessing which table owns a column.
    if len(inspections) != 1:
        return None
    inspection = inspections[0]
    sheet_summaries: list[str] = []
    for sheet in inspection["sheets"]:
        if not isinstance(sheet, dict):
            continue
        names = _header_names(sheet.get("header_candidates"))
        sheet_name = sheet.get("sheet_name")
        if names and isinstance(sheet_name, str):
            sheet_summaries.append(f"「{sheet_name}」: {'、'.join(names)}")
    if not sheet_summaries:
        return None
    title = inspection["title"]
    if len(sheet_summaries) == 1:
        return f"{title}の{sheet_summaries[0]}が、確認できる列見出しです。"
    joined = "\n".join(f"- {summary}" for summary in sheet_summaries)
    return f"{title}で確認できる列見出しは、シート別に次のとおりです。\n{joined}"


def _header_names(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    names: list[str] = []
    for candidate in value:
        if not isinstance(candidate, dict) or not isinstance(
            candidate.get("columns"), list
        ):
            continue
        for column in candidate["columns"]:
            name = column.get("name") if isinstance(column, dict) else None
            if isinstance(name, str) and name.strip() and name not in names:
                names.append(name.strip())
    return names


def _prefer_exact_tool_answer(candidate: AgentAnswer) -> AgentAnswer:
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
