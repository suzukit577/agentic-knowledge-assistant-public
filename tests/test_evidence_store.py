"""Bound request-local evidence by source location."""

import unittest

from rag_app.evidence_store import EvidenceStore, bounded_evidence


class EvidenceStoreTest(unittest.TestCase):
    def test_assigns_distinct_ids_to_locators_in_one_tool_result(self) -> None:
        result = {
            "ok": True,
            "chunks": [
                {"document_id": "doc_guide", "page": 1, "content": "旧情報"},
                {"document_id": "doc_guide", "page": 8, "content": "採用情報"},
            ],
        }
        sources = [
            {"document_id": "doc_guide", "locator": "page 2"},
            {"document_id": "doc_guide", "locator": "page 9"},
        ]
        store = EvidenceStore()

        added = store.add(result, sources=sources)

        self.assertEqual(len(added), 2)
        self.assertNotEqual(added[0]["evidence_id"], added[1]["evidence_id"])
        self.assertEqual(added[0]["observation"]["content"], "旧情報")
        self.assertEqual(added[1]["observation"]["content"], "採用情報")

    def test_bounding_preserves_existing_evidence_identity(self) -> None:
        store = EvidenceStore()
        original = store.add(
            {"ok": True, "document_id": "doc_guide", "content": "根拠"}
        )

        selected = bounded_evidence(original)

        self.assertEqual(selected[0]["evidence_id"], original[0]["evidence_id"])


if __name__ == "__main__":
    unittest.main()
