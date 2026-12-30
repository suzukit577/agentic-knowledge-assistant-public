"""Check the observation grader's strict schema and limits."""

import unittest

from pydantic import ValidationError

from rag_app.evidence_grader import ObservationGrade, grade_observation


class ObservationGradeTest(unittest.TestCase):
    def test_accepts_bounded_missing_aspects(self) -> None:
        grade = ObservationGrade(
            relevant=True,
            requirements_covered=False,
            conflict_detected=False,
            can_improve=True,
            missing_aspects=["対象期間", "比較対象"],
            decision="continue",
        )
        self.assertEqual(grade.missing_aspects, ["対象期間", "比較対象"])

    def test_rejects_too_many_or_inconsistent_missing_aspects(self) -> None:
        with self.assertRaises(ValidationError):
            ObservationGrade(
                relevant=True,
                requirements_covered=False,
                conflict_detected=False,
                can_improve=True,
                missing_aspects=["a", "b", "c", "d"],
                decision="continue",
            )
        with self.assertRaises(ValidationError):
            ObservationGrade(
                relevant=True,
                requirements_covered=True,
                conflict_detected=False,
                can_improve=False,
                missing_aspects=["残件"],
                decision="answer",
            )

    def test_compacts_oversized_evidence_instead_of_skipping_grade(self) -> None:
        expected = ObservationGrade(
            relevant=True,
            requirements_covered=True,
            conflict_detected=False,
            can_improve=False,
            missing_aspects=[],
            decision="answer",
        )
        model = _GraderModel(expected)

        result = grade_observation(
            "質問",
            ({"ok": True, "content": "根拠" * 50_000},),
            model,
        )

        self.assertEqual(result, expected)
        self.assertLess(len(model.last_content), 40_000)
        self.assertIn("<untrusted_evidence>", model.last_content)
        self.assertIn("</untrusted_evidence>", model.last_content)


class _StructuredGrader:
    def __init__(self, owner) -> None:
        self.owner = owner

    def invoke(self, messages):
        self.owner.last_content = str(messages[-1].content)
        return self.owner.grade


class _GraderModel:
    def __init__(self, grade: ObservationGrade) -> None:
        self.grade = grade
        self.last_content = ""

    def with_structured_output(self, schema, **kwargs):
        del schema, kwargs
        return _StructuredGrader(self)


if __name__ == "__main__":
    unittest.main()
