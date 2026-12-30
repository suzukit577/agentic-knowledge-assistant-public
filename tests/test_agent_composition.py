"""Check that plans requiring multiple capabilities combine specialists."""

import unittest
from unittest.mock import patch

from rag_app.agent_composition import (
    ComposedCandidate,
    answer_composite_question,
    needs_composition,
)
from rag_app.agents.runtime import AgentAnswer
from rag_app.workspace_models import DocumentCapability


class AgentCompositionTest(unittest.TestCase):
    def test_detects_cross_format_plan(self) -> None:
        self.assertTrue(
            needs_composition(
                {
                    DocumentCapability.TABLE_ANALYSIS,
                    DocumentCapability.TEXT_INSPECTION,
                },
                "search",
            )
        )
        self.assertFalse(
            needs_composition({DocumentCapability.SEMANTIC_SEARCH}, "search")
        )

    @patch("rag_app.agent_composition.select_tabular_route", return_value="csv")
    @patch("rag_app.agent_composition.answer_retrieval_question")
    @patch("rag_app.agent_composition.answer_csv_question")
    def test_runs_both_specialists_and_combines_evidence(
        self,
        csv_answer,
        retrieval_answer,
        _select_route,
    ) -> None:
        csv_answer.return_value = AgentAnswer(
            "表では10件です",
            "CSV集計",
            ({"ok": True, "document_id": "doc_table"},),
        )
        retrieval_answer.return_value = AgentAnswer(
            "本文では対象を説明しています",
            "本文検索",
            ({"ok": True, "document_id": "doc_text"},),
        )
        model = _SynthesisModel()

        result = answer_composite_question(
            "件数と定義を教えて",
            ("件数", "定義"),
            {
                DocumentCapability.TABLE_ANALYSIS,
                DocumentCapability.TEXT_INSPECTION,
            },
            "search",
            object(),
            object(),
            model,
            None,
        )

        self.assertEqual(result.answer, "対象は10件で、本文に定義があります")
        self.assertEqual(set(result.source_ids), {"doc_table", "doc_text"})
        csv_answer.assert_called_once()
        retrieval_answer.assert_called_once()


class _SynthesisModel:
    def with_structured_output(self, schema, **kwargs):
        del schema, kwargs
        return self

    def invoke(self, messages):
        del messages
        return ComposedCandidate(
            answer="対象は10件で、本文に定義があります",
            reason="表と本文を統合",
        )


if __name__ == "__main__":
    unittest.main()
