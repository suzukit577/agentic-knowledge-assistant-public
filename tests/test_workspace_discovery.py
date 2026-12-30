"""Check secure and reproducible document discovery across arbitrary directory structures."""

import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.corpus_manifest_models import CorpusManifest, ManifestArtifact
from rag_app.corpus_receipt import InstalledArtifact, InstalledFile, write_receipt
from rag_app.workspace_discovery import discover_workspace
from rag_app.workspace_models import DocumentCapability
from tests.workspace_fixtures import write_demo_pdf


class WorkspaceDiscoveryTest(unittest.TestCase):
    """Exclude unsafe files from the snapshot independently of directory names."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name).resolve()
        self.demo_root = self.root / "demo" / "current"
        self.user_root = self.root / "user"
        self.user_root.mkdir(parents=True)
        self.manifest = write_demo_pdf(self.demo_root)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_discovers_demo_and_arbitrary_user_hierarchy(self) -> None:
        first = self.user_root / "部門A" / "任意名" / "同名.csv"
        second = self.user_root / "全く別の階層" / "同名.csv"
        first.parent.mkdir(parents=True)
        second.parent.mkdir(parents=True)
        first.write_text("項目,値\nA,1\n", encoding="utf-8")
        second.write_text("項目,値\nB,2\n", encoding="utf-8")

        snapshot = discover_workspace(
            manifest=self.manifest,
            demo_root=self.demo_root,
            user_root=self.user_root,
        )

        self.assertEqual(len(snapshot.documents), 3)
        csv_records = [item for item in snapshot.documents if item.extension == ".csv"]
        self.assertEqual(len(csv_records), 2)
        self.assertEqual(len({item.document_id for item in csv_records}), 2)
        self.assertTrue(
            all(
                DocumentCapability.TABLE_ANALYSIS in item.capabilities
                for item in csv_records
            )
        )
        self.assertEqual(
            {item.collection for item in csv_records},
            {"user-documents"},
        )

    def test_ignores_hidden_temporary_unsupported_and_corrupt_files(self) -> None:
        candidates = {
            ".hidden.txt": "hidden",
            "~$draft.docx": "temporary",
            "notes.lock": "lock",
            "binary.exe": "unsupported",
            "broken.pdf": "not a pdf",
            "valid.md": "# 利用可能",
        }
        for name, content in candidates.items():
            (self.user_root / name).write_text(content, encoding="utf-8")

        snapshot = discover_workspace(
            manifest=self.manifest,
            demo_root=self.demo_root,
            user_root=self.user_root,
        )

        self.assertEqual(
            [item.title for item in snapshot.documents if item.role == "user_document"],
            ["valid.md"],
        )

    def test_ignores_symlink_even_when_target_is_inside_root(self) -> None:
        target = self.user_root / "source.txt"
        target.write_text("source", encoding="utf-8")
        link = self.user_root / "linked.txt"
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("This environment cannot create symbolic links.")

        snapshot = discover_workspace(
            manifest=self.manifest,
            demo_root=self.demo_root,
            user_root=self.user_root,
        )

        self.assertEqual(
            [item.title for item in snapshot.documents if item.role == "user_document"],
            ["source.txt"],
        )

    def test_same_files_produce_stable_ids_and_snapshot(self) -> None:
        path = self.user_root / "manual.txt"
        path.write_text("same content", encoding="utf-8")

        first = discover_workspace(self.manifest, self.demo_root, self.user_root)
        second = discover_workspace(self.manifest, self.demo_root, self.user_root)

        self.assertEqual(first.snapshot_id, second.snapshot_id)
        self.assertEqual(
            [item.document_id for item in first.documents],
            [item.document_id for item in second.documents],
        )
        self.assertNotEqual(first.created_at, "")

    def test_content_change_changes_user_fingerprint_and_snapshot(self) -> None:
        path = self.user_root / "manual.txt"
        path.write_text("before", encoding="utf-8")
        before = discover_workspace(self.manifest, self.demo_root, self.user_root)
        path.write_text("after", encoding="utf-8")

        after = discover_workspace(self.manifest, self.demo_root, self.user_root)

        self.assertNotEqual(before.user_root_fingerprint, after.user_root_fingerprint)
        self.assertNotEqual(before.snapshot_id, after.snapshot_id)

    def test_public_projection_does_not_disclose_paths_or_hashes(self) -> None:
        path = self.user_root / "nested" / "manual.txt"
        path.parent.mkdir()
        path.write_text("public projection", encoding="utf-8")

        snapshot = discover_workspace(self.manifest, self.demo_root, self.user_root)
        serialized = repr(snapshot.public_documents)

        self.assertNotIn(str(self.root), serialized)
        self.assertNotIn("nested", serialized)
        self.assertNotIn(hashlib.sha256(path.read_bytes()).hexdigest(), serialized)

    def test_gif_package_keeps_unsupported_members_out_of_workspace(self) -> None:
        """Hide unsupported formats even when files are retained for package verification."""

        demo_root = self.root / "gif" / "current"
        source = demo_root / "artifacts" / "GIF-2.3.zip"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"reviewed archive")
        files = {
            "documents/gif/README.md": b"# GIF",
            "documents/gif/model.svg": b"<svg/>",
            "documents/gif/schema.xsd": b"<schema/>",
            "documents/gif/license": b"CC0-1.0",
        }
        installed_files = []
        for relative, content in files.items():
            path = demo_root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            installed_files.append(
                InstalledFile(
                    path=relative,
                    size=len(content),
                    sha256=hashlib.sha256(content).hexdigest(),
                )
            )
        source_digest = hashlib.sha256(source.read_bytes()).hexdigest()
        artifact = ManifestArtifact(
            logical_id="gif",
            title="GIF 2.3",
            role="reference_bundle",
            source_url="https://www.digital.go.jp/assets/GIF-2.3.zip",
            source_updated_at="2026-03-24",
            file_name="GIF-2.3.zip",
            media_type="application/zip",
            sha256=source_digest,
            expected_size=source.stat().st_size,
            max_download_bytes=1024,
            archive_policy=None,
        )
        manifest = CorpusManifest(
            corpus_id="government-interoperability-framework",
            corpus_version="2.3",
            title="GIF",
            landing_page_url="https://www.digital.go.jp/policies/example",
            publisher="デジタル庁",
            license_name="CC0-1.0",
            license_url=(
                "https://github.com/digital-go-jp/GIF/blob/"
                "201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license"
            ),
            attribution="出典: デジタル庁",
            modified_notice="本プロジェクトが加工",
            artifacts=(artifact,),
            manifest_sha256="b" * 64,
        )
        write_receipt(
            demo_root,
            manifest,
            (
                InstalledArtifact(
                    logical_id="gif",
                    source_path="artifacts/GIF-2.3.zip",
                    actual_size=source.stat().st_size,
                    actual_sha256=source_digest,
                    documents=tuple(installed_files),
                ),
            ),
        )

        snapshot = discover_workspace(manifest, demo_root, self.user_root)

        self.assertEqual(
            [document.title for document in snapshot.documents],
            ["README.md"],
        )


if __name__ == "__main__":
    unittest.main()
