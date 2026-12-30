"""Check standalone query construction using only public conversation history."""

import json
import unittest

from rag_app.contextualizer import (
    MAX_HISTORY_CHARS,
    MAX_HISTORY_TURNS,
    ContextTurn,
    contextualize_question,
)


class FakeStructuredModel:
    """Record structured output calls and their payloads."""

    def __init__(self, response=None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.messages = None
        self.call_count = 0

    def with_structured_output(self, _schema, **_options):
        return self

    def invoke(self, messages):
        self.call_count += 1
        self.messages = messages
        if self.error is not None:
            raise self.error
        return self.response


class ContextualizerTest(unittest.TestCase):
    """Check history limits, reference resolution and safe fallback behavior."""

    def test_skips_model_without_history(self) -> None:
        model = FakeStructuredModel(error=AssertionError("must not be called"))

        result = contextualize_question(" 単独の質問 ", (), model)

        self.assertEqual(result.standalone_question, "単独の質問")
        self.assertEqual(model.call_count, 0)

    def test_rewrites_follow_up_with_public_titles_only(self) -> None:
        model = FakeStructuredModel(
            {
                "action": "search",
                "standalone_question": "DS-100の対象読者を教えて",
                "clarification_question": "",
            }
        )
        history = (
            ContextTurn(
                question="DS-100の概要を教えて",
                answer="概要を確認しました",
                source_titles=(
                    "DS-100 デジタル・ガバメント推進標準ガイドライン",
                    "/private/secret.pdf",
                ),
            ),
        )

        result = contextualize_question("その対象読者は？", history, model)

        self.assertEqual(result.standalone_question, "DS-100の対象読者を教えて")
        payload = json.loads(model.messages[1].content)
        self.assertEqual(
            payload["conversation_history"][0]["source_titles"],
            ["DS-100 デジタル・ガバメント推進標準ガイドライン"],
        )
        self.assertNotIn("/private", model.messages[1].content)

    def test_history_is_context_not_answer_evidence(self) -> None:
        model = FakeStructuredModel(
            {
                "action": "search",
                "standalone_question": "DS-120に記載された期限を確認する",
                "clarification_question": "",
            }
        )
        history = (ContextTurn("期限は？", "期限は2030年です"),)

        contextualize_question("根拠は？", history, model)

        system_prompt = model.messages[0].content
        self.assertIn("過去の回答を事実の根拠として採用しない", system_prompt)
        self.assertIn("後段のRAG", system_prompt)

    def test_returns_clarification_or_falls_back_safely(self) -> None:
        clarify = FakeStructuredModel(
            {
                "action": "clarify",
                "standalone_question": "",
                "clarification_question": "どの資料を確認しますか？",
            }
        )
        result = contextualize_question(
            "それはいつまで？",
            (ContextTurn("期限を確認", "候補が複数あります"),),
            clarify,
        )
        self.assertTrue(result.needs_clarification)
        self.assertEqual(result.clarification_question, "どの資料を確認しますか？")

        for model in (
            FakeStructuredModel(error=RuntimeError("provider failure")),
            FakeStructuredModel({"action": "search"}),
        ):
            with self.subTest(model=model):
                fallback = contextualize_question(
                    "その担当は？",
                    (ContextTurn("資料を確認", "確認しました"),),
                    model,
                )
                self.assertEqual(fallback.standalone_question, "その担当は？")

    def test_limits_recent_history_and_source_count(self) -> None:
        model = FakeStructuredModel(
            {
                "action": "search",
                "standalone_question": "質問",
                "clarification_question": "",
            }
        )
        history = tuple(
            ContextTurn(
                question=f"question-{index}-" + "q" * 2_500,
                answer=f"answer-{index}-" + "a" * 2_500,
                source_titles=tuple(f"source-{source}.pdf" for source in range(20)),
            )
            for index in range(MAX_HISTORY_TURNS + 2)
        )

        contextualize_question("質問", history, model)

        records = json.loads(model.messages[1].content)["conversation_history"]
        self.assertLessEqual(len(records), MAX_HISTORY_TURNS)
        self.assertLessEqual(
            len(json.dumps(records, ensure_ascii=False, separators=(",", ":"))),
            MAX_HISTORY_CHARS,
        )
        self.assertTrue(records[-1]["user_question"].startswith("question-7-"))
        self.assertLessEqual(len(records[-1]["source_titles"]), 10)


if __name__ == "__main__":
    unittest.main()
