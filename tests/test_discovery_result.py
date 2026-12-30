"""Treat empty document listings as proof of absence only after a complete scan."""

import unittest

from rag_app.tools.discovery_result import complete_discovery_result


class DiscoveryResultTest(unittest.TestCase):
    def test_marks_complete_zero_result_as_deterministic_absence(self) -> None:
        result = complete_discovery_result(
            {"ok": True, "matched_count": 0, "documents": [], "truncated": False}
        )

        self.assertTrue(result["coverage_complete"])
        self.assertEqual(result["answer"], "該当なし")
        self.assertTrue(result["answer_is_deterministic"])

    def test_does_not_claim_absence_when_result_is_truncated(self) -> None:
        result = complete_discovery_result(
            {"ok": True, "matched_count": 2, "documents": [], "truncated": True}
        )

        self.assertFalse(result["coverage_complete"])
        self.assertNotIn("answer", result)


if __name__ == "__main__":
    unittest.main()
