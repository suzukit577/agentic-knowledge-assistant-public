"""定型質問表を使わず、会話と資料調査をpromptで分けることを検証する"""

import unittest
from types import SimpleNamespace

from pydantic import ValidationError

from rag_app.conversation_planner import ConversationDecision, plan_conversation
from rag_app.workspace_models import DocumentCapability


class _StructuredModel:
    """会話promptとstrict schema指定を記録するfake model"""

    def __init__(self, value) -> None:
        self.value = value
        self.messages = None
        self.options = None

    def with_structured_output(self, schema, **options):
        self.options = (schema, options)
        return self

    def invoke(self, messages):
        self.messages = messages
        return self.value


class ConversationPlannerTest(unittest.TestCase):
    """自由文の表記揺れを列挙せず、model判断を安全な二択へ閉じる"""

    def setUp(self) -> None:
        self.snapshot = SimpleNamespace(
            documents=(
                SimpleNamespace(
                    title="DS-100",
                    extension=".pdf",
                    capabilities=frozenset(
                        {
                            DocumentCapability.SEMANTIC_SEARCH,
                            DocumentCapability.TEXT_INSPECTION,
                        }
                    ),
                ),
                SimpleNamespace(
                    title="要件定義書テンプレート",
                    extension=".docx",
                    capabilities=frozenset(
                        {
                            DocumentCapability.SEMANTIC_SEARCH,
                            DocumentCapability.STYLE_INSPECTION,
                        }
                    ),
                ),
            )
        )

    def test_uses_prompt_generated_conversation_answer(self) -> None:
        expected = ConversationDecision(
            action="respond",
            message=(
                "文書の検索や比較、表の集計をお手伝いできます。"
                "たとえば、2つのガイドラインの違いを聞いてください。"
            ),
        )
        model = _StructuredModel(expected)

        result = plan_conversation("どんな相談に乗れる？", self.snapshot, model)

        self.assertEqual(result, expected)
        schema, options = model.options
        self.assertIs(schema, ConversationDecision)
        self.assertEqual(options, {"method": "json_schema", "strict": True})
        prompt = "\n".join(str(message.content) for message in model.messages)
        self.assertIn("どんな相談に乗れる？", prompt)
        self.assertIn("現在の資料数: 2", prompt)
        self.assertIn(".pdf", prompt)
        self.assertIn("固定回答", prompt)

    def test_english_help_uses_the_question_language_and_current_catalog_label(
        self,
    ) -> None:
        """英語の案内も固定回答にせず、画面にある操作名を会話モデルへ渡す"""

        question = "What can you help me do with my documents?"
        expected = ConversationDecision(
            action="respond", message="Choose Documents to browse the collection."
        )
        model = _StructuredModel(expected)

        self.assertEqual(plan_conversation(question, self.snapshot, model), expected)
        instruction, context = model.messages
        self.assertIn("英語の質問には英語で答える", instruction.content)
        self.assertIn("Documents", context.content)
        self.assertIn(question, context.content)
        self.assertNotIn(expected.message, context.content)

    def test_returns_natural_preface_without_answering_document_question(self) -> None:
        expected = ConversationDecision(
            action="research",
            message="2つの資料で役割がどう違うか、比較する軸をそろえて調べます。",
        )

        result = plan_conversation(
            "DS-100とDS-110の役割を比較して",
            self.snapshot,
            _StructuredModel(expected),
        )

        self.assertEqual(result, expected)

    def test_rejects_long_research_preface_and_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError):
            ConversationDecision(action="research", message="長" * 241)
        with self.assertRaises(ValidationError):
            ConversationDecision.model_validate(
                {"action": "respond", "message": "こんにちは", "extra": True}
            )

    def test_returns_none_when_model_or_schema_fails(self) -> None:
        model = _StructuredModel({"action": "unsupported", "message": "回答"})
        self.assertIsNone(plan_conversation("質問", self.snapshot, model))

        failing = _StructuredModel(None)
        failing.invoke = lambda _messages: (_ for _ in ()).throw(RuntimeError("fail"))
        self.assertIsNone(plan_conversation("質問", self.snapshot, failing))


if __name__ == "__main__":
    unittest.main()
