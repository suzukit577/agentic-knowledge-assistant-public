"""Check consistent answers to table structure questions using tool results."""

import unittest

from rag_app.agents.agent_output import AgentAnswer
from rag_app.agents.spreadsheet_answer import prefer_spreadsheet_answer


class SpreadsheetAnswerTest(unittest.TestCase):
    def test_builds_deterministic_column_answer_from_one_workbook(self) -> None:
        candidate = AgentAnswer(
            "表全体はわかりません。",
            "Agent候補",
            (
                {
                    "ok": True,
                    "title": "WBS例.xlsx",
                    "sheets": [
                        {
                            "sheet_name": "WBS",
                            "header_candidates": [
                                {
                                    "row": 3,
                                    "columns": [
                                        {"column": "A", "name": "作業"},
                                        {"column": "B", "name": "担当"},
                                    ],
                                }
                            ],
                        }
                    ],
                },
            ),
        )

        result = prefer_spreadsheet_answer("どのような列がありますか。", candidate)

        self.assertEqual(
            result.answer,
            "WBS例.xlsxの「WBS」: 作業、担当が、確認できる列見出しです。",
        )
        self.assertTrue(result.evidence[-1]["answer_is_deterministic"])
        self.assertEqual(result.evidence[-1]["answer"], result.answer)

    def test_does_not_guess_when_question_or_workbook_is_ambiguous(self) -> None:
        candidate = AgentAnswer("候補", "理由", ({"ok": True, "sheets": []},))

        self.assertIs(
            prefer_spreadsheet_answer("合計を教えてください。", candidate),
            candidate,
        )


if __name__ == "__main__":
    unittest.main()
