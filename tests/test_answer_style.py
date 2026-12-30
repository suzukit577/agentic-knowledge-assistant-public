"""Check that the answer format fits the question's intent."""

import unittest

from rag_app.answer_style import answer_style_instruction, select_answer_format


class AnswerStyleTest(unittest.TestCase):
    def test_selects_comparison_steps_and_default(self) -> None:
        self.assertEqual(select_answer_format("2資料の違いを比較して"), "comparison")
        self.assertEqual(select_answer_format("申請手順を教えて"), "steps")
        self.assertEqual(select_answer_format("目的は何ですか"), "concise")

    def test_instruction_requires_direct_grounded_language(self) -> None:
        instruction = answer_style_instruction("list")
        self.assertIn("前置きは書かない", instruction)
        self.assertIn("推測を足さない", instruction)
        self.assertIn("英語の質問には英語で答え", instruction)
        self.assertIn("資料名や引用は原文のまま", instruction)


if __name__ == "__main__":
    unittest.main()
