"""Validate the tool agent's final JSON and convert it to the internal answer type."""

import json
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SupportedClaim:
    """Map an answer claim to the evidence IDs supporting it."""

    statement: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class AgentAnswer:
    """An agent's answer, explanation and tool evidence for the verifier."""

    answer: str
    reason: str
    evidence: tuple[dict, ...] = ()
    claims: tuple[SupportedClaim, ...] = ()

    @property
    def source_ids(self) -> tuple[str, ...]:
        """Collect only public document IDs from accepted evidence."""

        accepted = set(self.citation_evidence_ids)
        found: list[str] = []
        for item in self.evidence:
            if accepted and item.get("evidence_id") not in accepted:
                continue
            _collect_document_ids(item.get("source", item), found)
        return tuple(dict.fromkeys(found))

    @property
    def citation_evidence_ids(self) -> tuple[str, ...]:
        """Return locator-level evidence IDs used by the claims."""

        if self.claims:
            return tuple(
                dict.fromkeys(
                    evidence_id
                    for claim in self.claims
                    for evidence_id in claim.evidence_ids
                )
            )
        return tuple(
            dict.fromkeys(
                item["evidence_id"]
                for item in self.evidence
                if isinstance(item.get("evidence_id"), str)
                and isinstance(item.get("source"), dict)
            )
        )


def parse_agent_answer(content: object) -> AgentAnswer | None:
    """Allow Markdown fences and require the answer and reason fields with no extra keys."""

    if not isinstance(content, str):
        return None
    text = content.strip()
    if text.startswith("```") and text.endswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(result, dict) or set(result) != {"answer", "reason"}:
        return None
    answer = result.get("answer")
    reason = result.get("reason")
    if not isinstance(answer, str) or not answer.strip():
        return None
    if not isinstance(reason, str):
        return None
    return AgentAnswer(answer=answer.strip(), reason=reason.strip())


def _collect_document_ids(value: object, found: list[str]) -> None:
    if isinstance(value, dict):
        document_id = value.get("document_id")
        if isinstance(document_id, str) and document_id.startswith("doc_"):
            found.append(document_id)
        for item in value.values():
            _collect_document_ids(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_document_ids(item, found)


__all__ = ["AgentAnswer", "SupportedClaim", "parse_agent_answer"]
