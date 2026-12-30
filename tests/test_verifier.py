"""Reject unsupported revisions and unverified claims of absence."""

import json
import unittest

from rag_app.agents.runtime import AgentAnswer
from rag_app.agents.verifier import VerifierVerdict, verify_answer


class AnswerVerifierTest(unittest.TestCase):
    """Evaluate only supplied evidence without additional searches."""

    def test_revises_answer_once_using_only_evidence(self) -> None:
        model = FakeVerifierModel("revised", "申請前", "表記を修正")
        candidate = AgentAnswer(
            "申請前（手続き開始前）",
            "公開ガイド",
            (
                {
                    "ok": True,
                    "chunks": [
                        {
                            "document_id": "doc_guide",
                            "content": "申請前に確認する",
                        }
                    ],
                },
            ),
        )

        result = verify_answer("いつ確認しますか", candidate, model)

        self.assertEqual(result.answer, "申請前")
        self.assertEqual(model.calls, 1)
        self.assertIn("<untrusted_evidence>", model.last_content)
        self.assertIn("</untrusted_evidence>", model.last_content)

    def test_rejects_revised_value_not_present_in_evidence(self) -> None:
        model = FakeVerifierModel("revised", "承認後", "修正")
        candidate = AgentAnswer(
            "申請前",
            "公開ガイド",
            ({"ok": True, "document_id": "doc_guide", "content": "申請前に確認する"},),
        )

        self.assertIsNone(verify_answer("いつ確認しますか", candidate, model))

    def test_accepts_natural_revision_without_new_concrete_terms(self) -> None:
        """Allow paraphrases retaining the same specific terms without requiring exact text."""

        model = FakeVerifierModel(
            "revised",
            "確認できた列は、WBSとステークホルダーです。",
            "根拠内の列名だけに整理",
        )
        candidate = AgentAnswer(
            "確認できた列見出しはWBS、ステークホルダーです。",
            "表構造",
            (
                {
                    "ok": True,
                    "document_id": "doc_guide",
                    "header_candidates": [
                        {"name": "WBS"},
                        {"name": "ステークホルダー"},
                    ],
                },
            ),
        )

        result = verify_answer("どのような列がありますか", candidate, model)

        self.assertIsNotNone(result)
        self.assertEqual(
            result.answer,
            "確認できた列は、WBSとステークホルダーです。",
        )

    def test_rejects_answer_without_evidence(self) -> None:
        self.assertIsNone(
            verify_answer(
                "手順は？",
                AgentAnswer("申請前", "根拠なし"),
                ModelThatMustNotBeCalled(),
            )
        )

    def test_rejects_oversized_answer_without_model(self) -> None:
        candidate = AgentAnswer(
            "a" * 20_001,
            "長さ上限外",
            ({"ok": True, "content": "根拠"},),
        )

        self.assertIsNone(
            verify_answer("説明してください", candidate, ModelThatMustNotBeCalled())
        )

    def test_absence_requires_complete_zero_match_evidence(self) -> None:
        incomplete = AgentAnswer(
            "該当なし",
            "検索0件",
            (
                {
                    "ok": True,
                    "matched_count": 0,
                    "coverage_complete": False,
                    "truncated": False,
                    "answer": "該当なし",
                },
            ),
        )

        self.assertIsNone(
            verify_answer("該当資料は？", incomplete, ModelThatMustNotBeCalled())
        )

    def test_leading_unknown_answer_requires_complete_search(self) -> None:
        """Keep an abstention unresolved if search coverage was incomplete."""

        candidate = AgentAnswer(
            "わかりません。取得できた検索結果では確認できませんでした。",
            "検索結果に一致なし",
            (
                {
                    "ok": True,
                    "matched_count": 0,
                    "coverage_complete": False,
                    "truncated": False,
                },
            ),
        )

        self.assertIsNone(
            verify_answer("資料にありますか", candidate, ModelThatMustNotBeCalled())
        )

    def test_english_absence_needs_the_same_complete_search(self) -> None:
        """Reject English claims of absence based on truncated searches."""

        for text in (
            "No matches found.",
            "I don't know.",
            "No matching documents.",
            "No issues were recorded for this project.",
            "No entries have been found.",
        ):
            with self.subTest(answer=text):
                candidate = AgentAnswer(
                    text,
                    "No matches in the first page",
                    ({"ok": True, "coverage_complete": False, "truncated": True},),
                )
                rejected = []
                self.assertIsNone(
                    verify_answer(
                        "Any matching files?",
                        candidate,
                        ModelThatMustNotBeCalled(),
                        on_reject=rejected.append,
                    )
                )
                self.assertEqual(rejected, ["absence_coverage_incomplete"])

    def test_revision_cannot_turn_an_incomplete_search_into_an_absence(self):
        text = "No audit findings were recorded for this project."
        model = FakeVerifierModel("revised", text, "No results in the excerpt")
        candidate = AgentAnswer(
            "The excerpt lists the project.",
            "Incomplete search",
            (
                {
                    "ok": True,
                    "document_id": "doc_audit",
                    "content": text,
                    "coverage_complete": False,
                    "truncated": True,
                },
            ),
        )
        rejected = []
        self.assertIsNone(
            verify_answer(
                "What did the audit find?", candidate, model, on_reject=rejected.append
            )
        )
        self.assertEqual(rejected, ["absence_coverage_incomplete"])

    def test_a_negative_policy_rule_is_not_a_zero_match_claim(self):
        text = "No signature is required for this form."
        model = FakeVerifierModel("accept", "", "The rule is explicit")
        candidate = AgentAnswer(
            text, "Policy", ({"ok": True, "document_id": "doc_rule", "content": text},)
        )
        self.assertIsNotNone(verify_answer("Must I sign?", candidate, model))
        self.assertEqual(model.calls, 1)

    def test_accepts_deterministic_tool_answer_without_model(self) -> None:
        candidate = AgentAnswer(
            "42件",
            "表集計",
            (
                {
                    "ok": True,
                    "answer": "42件",
                    "answer_is_deterministic": True,
                },
            ),
        )

        result = verify_answer("件数は？", candidate, ModelThatMustNotBeCalled())

        self.assertEqual(result.answer, "42件")

    def test_accept_status_keeps_candidate_value(self) -> None:
        model = FakeVerifierModel("accept", "承認後", "受理")
        candidate = AgentAnswer(
            "申請前",
            "公開ガイド",
            ({"ok": True, "document_id": "doc_guide", "content": "申請前、承認後"},),
        )

        result = verify_answer("いつ確認しますか", candidate, model)

        self.assertEqual(result.answer, "申請前")

    def test_accepts_grounded_multiline_enumeration(self) -> None:
        answer = "主要な章立てです。\n1. 業務要件\n2. 機能要件\n3. 非機能要件"
        model = FakeVerifierModel("accept", "主要な章立てです。", "根拠と一致")
        candidate = AgentAnswer(
            answer,
            "目次",
            ({"ok": True, "document_id": "doc_guide", "content": answer},),
        )

        result = verify_answer("章立ては？", candidate, model)

        self.assertEqual(result.answer, answer)

    def test_verifier_requests_verbatim_claims_from_the_selected_answer(self) -> None:
        candidate = AgentAnswer(
            "申請の前に確認します。",
            "公開ガイド",
            (
                {
                    "ok": True,
                    "document_id": "doc_guide",
                    "content": "申請の前に確認します。",
                },
            ),
        )
        model = FakeVerifierModel("accept", "", "文中の一節を引用")
        model.claim_statement = "申請の前に"

        result = verify_answer("いつ確認しますか", candidate, model)

        self.assertIsNotNone(result)
        self.assertIn("accept", model.system_prompt)
        self.assertIn("候補回答の本文から", model.system_prompt)
        self.assertIn("修正後の answer から", model.system_prompt)
        self.assertIn("連続した文字列をそのまま抜き出す", model.system_prompt)
        self.assertEqual(result.claims[0].statement, "申請の前に")

    def test_rejects_paraphrased_claim_even_with_a_valid_evidence_id(self) -> None:
        candidate = AgentAnswer(
            "申請の前に確認します。",
            "公開ガイド",
            ({"ok": True, "document_id": "doc_guide", "content": "申請前に確認"},),
        )
        model = FakeVerifierModel("accept", "", "表現を変更")
        model.claim_statement = "申請前に確認"
        rejected = []

        result = verify_answer(
            "いつ確認しますか", candidate, model, on_reject=rejected.append
        )

        self.assertIsNone(result)
        self.assertEqual(rejected, ["invalid_claim_citations"])

    def test_partial_answer_with_negative_phrase_is_not_absence(self) -> None:
        model = FakeVerifierModel("accept", "", "部分回答を受理")
        candidate = AgentAnswer(
            "Aは確認できました。Bは記載されていないため不明です。",
            "Aの根拠",
            ({"ok": True, "document_id": "doc_guide", "content": "Aは確認できる"},),
        )

        result = verify_answer("AとBは？", candidate, model)

        self.assertIsNotNone(result)

    def test_structured_verdict_rejects_array_without_attribute_error(self) -> None:
        candidate = AgentAnswer(
            "申請前",
            "公開ガイド",
            ({"ok": True, "document_id": "doc_guide", "content": "申請前に確認する"},),
        )

        self.assertIsNone(
            verify_answer("いつ確認しますか", candidate, InvalidVerifierModel())
        )


class _StructuredVerifier:
    """Simulate a model returning just the verifier response."""

    def __init__(self, owner) -> None:
        self.owner = owner

    def invoke(self, messages):
        self.owner.calls += 1
        content = messages[-1].content
        self.owner.last_content = content
        self.owner.system_prompt = messages[0].content
        candidate_answer = content.split("# 候補回答\n", 1)[1].split("\n\n#", 1)[0]
        evidence_payload = content.split("<untrusted_evidence>\n", 1)[1].split(
            "\n</untrusted_evidence>", 1
        )[0]
        evidence_id = json.loads(evidence_payload)[0]["evidence_id"]
        return VerifierVerdict(
            status=self.owner.status,
            answer=self.owner.answer,
            reason=self.owner.reason,
            claims=(
                []
                if self.owner.status == "reject"
                else [
                    {
                        "statement": self.owner.claim_statement or candidate_answer,
                        "evidence_ids": [evidence_id],
                    }
                ]
            ),
        )


class FakeVerifierModel:
    """Simulate the verifier through the structured output interface."""

    def __init__(self, status: str, answer: str, reason: str) -> None:
        self.status = status
        self.answer = answer
        self.reason = reason
        self.claim_statement = answer if status == "revised" else ""
        self.calls = 0
        self.last_content = ""

    def with_structured_output(self, schema, **kwargs):
        del schema, kwargs
        return _StructuredVerifier(self)


class InvalidVerifierModel:
    """Return a provider response that violates the schema."""

    def with_structured_output(self, schema, **kwargs):
        del schema, kwargs
        return self

    def invoke(self, messages):
        del messages
        return []


class ModelThatMustNotBeCalled:
    """Detect unexpected model calls during deterministic decisions."""

    def invoke(self, messages):
        raise AssertionError("model must not be called")


if __name__ == "__main__":
    unittest.main()
