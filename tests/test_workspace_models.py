"""Check workspace invariants and external disclosure limits."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)


class WorkspaceModelsTest(unittest.TestCase):
    """Keep internal paths out of public models."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name).resolve()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _record(self, document_id: str = "doc_" + "a" * 32) -> DocumentRecord:
        return DocumentRecord(
            document_id=document_id,
            snapshot_id="snap_" + "b" * 32,
            local_path=self.root / "DS-100.pdf",
            relative_path=Path("demo/DS-100.pdf"),
            title="DS-100 デジタル・ガバメント推進標準ガイドライン",
            collection="digital-agency-guidelines",
            role="guideline",
            extension=".pdf",
            media_type="application/pdf",
            sha256="c" * 64,
            publisher="デジタル庁",
            source_url="https://www.digital.go.jp/example.pdf",
            license_name="PDL1.0",
            license_url=(
                "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0"
            ),
            capabilities=frozenset({DocumentCapability.SEMANTIC_SEARCH}),
        )

    def test_projects_only_allowlisted_public_fields(self) -> None:
        public = self._record().to_public()

        self.assertEqual(public.publisher, "デジタル庁")
        self.assertEqual(public.capabilities, ("semantic_search",))
        self.assertFalse(hasattr(public, "local_path"))
        self.assertFalse(hasattr(public, "relative_path"))
        self.assertFalse(hasattr(public, "sha256"))
        self.assertNotIn(str(self.root), repr(public))

    def test_rejects_invalid_ids_and_unsafe_relative_paths(self) -> None:
        with self.assertRaises(ValueError):
            self._record("file_001")
        record = self._record()
        with self.assertRaises(ValueError):
            DocumentRecord(
                **{
                    **record.__dict__,
                    "relative_path": Path("../outside.pdf"),
                }
            )

    def test_snapshot_rejects_duplicate_document_ids(self) -> None:
        record = self._record()

        with self.assertRaises(ValueError):
            DocumentWorkspaceSnapshot(
                snapshot_id=record.snapshot_id,
                created_at="2026-10-04T00:00:00Z",
                documents=(record, record),
                user_root_fingerprint="d" * 64,
            )

    def test_snapshot_resolves_only_known_opaque_ids(self) -> None:
        record = self._record()
        snapshot = DocumentWorkspaceSnapshot(
            snapshot_id=record.snapshot_id,
            created_at="2026-10-04T00:00:00Z",
            documents=(record,),
            user_root_fingerprint="d" * 64,
        )

        self.assertIs(snapshot.resolve(record.document_id), record)
        with self.assertRaises(KeyError):
            snapshot.resolve("doc_" + "f" * 32)


if __name__ == "__main__":
    unittest.main()
