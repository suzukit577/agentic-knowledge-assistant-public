"""Prefer definitive tool answers even when evidence carries IDs."""

import unittest

from rag_app.agents.agent_output import AgentAnswer
from rag_app.agents.csv import _prefer_deterministic_group_extreme_answer
from rag_app.agents.document_calculation import (
    _prefer_deterministic_calculation_answer,
)
from rag_app.agents.multi_document import _prefer_deterministic_answer
from rag_app.agents.spreadsheet_answer import prefer_spreadsheet_answer


def _evidence(observation: dict, suffix: str = "1") -> dict:
    return {
        "evidence_id": f"ev_{suffix * 16}",
        "source": {"document_id": f"doc_{suffix * 64}"},
        "observation": observation,
    }


class DeterministicAgentAnswerTest(unittest.TestCase):
    def test_csv_keeps_evidence_identity_when_adding_requested_unit(self) -> None:
        candidate = AgentAnswer(
            "モデル候補",
            "根拠",
            (
                _evidence(
                    {
                        "ok": True,
                        "status": "unique",
                        "answer_is_deterministic": True,
                        "answer": "30",
                    }
                ),
            ),
        )

        result = _prefer_deterministic_group_extreme_answer("何歳ですか", candidate)

        self.assertEqual(result.answer, "30歳")
        self.assertEqual(result.evidence[0]["evidence_id"], "ev_1111111111111111")
        self.assertEqual(result.evidence[0]["observation"]["answer"], "30歳")

    def test_document_calculation_reads_wrapped_observation(self) -> None:
        candidate = AgentAnswer(
            "モデル候補",
            "根拠",
            (
                _evidence(
                    {
                        "ok": True,
                        "operation": "document_calculation",
                        "answer_is_deterministic": True,
                        "answer": "12.5%",
                    }
                ),
            ),
        )

        result = _prefer_deterministic_calculation_answer(candidate)

        self.assertEqual(result.answer, "12.5%")

    def test_multi_document_reads_wrapped_observation(self) -> None:
        candidate = AgentAnswer(
            "モデル候補",
            "根拠",
            (
                _evidence(
                    {
                        "ok": True,
                        "answer_is_deterministic": True,
                        "answer": "差は3件です。",
                    }
                ),
            ),
        )

        result = _prefer_deterministic_answer(candidate)

        self.assertEqual(result.answer, "差は3件です。")

    def test_spreadsheet_reads_wrapped_inspection(self) -> None:
        candidate = AgentAnswer(
            "モデル候補",
            "根拠",
            (
                _evidence(
                    {
                        "ok": True,
                        "title": "計画.xlsx",
                        "sheets": [
                            {
                                "sheet_name": "一覧",
                                "header_candidates": [
                                    {"columns": [{"name": "担当"}, {"name": "期限"}]}
                                ],
                            }
                        ],
                    }
                ),
            ),
        )

        result = prefer_spreadsheet_answer("どのような列がありますか", candidate)

        self.assertEqual(
            result.answer,
            "計画.xlsxの「一覧」: 担当、期限が、確認できる列見出しです。",
        )


if __name__ == "__main__":
    unittest.main()
