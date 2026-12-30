"""Check public manifest fields and integrity constraints."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.corpus_manifest import ManifestValidationError, load_manifest


def _manifest() -> dict[str, object]:
    return {
        "schema_version": 1,
        "corpus_id": "digital-agency-guidelines",
        "corpus_version": "2026-07-15",
        "title": "デジタル社会推進標準ガイドライン",
        "landing_page_url": "https://www.digital.go.jp/resources/standard_guidelines",
        "publisher": "デジタル庁",
        "license_name": "PDL1.0",
        "license_url": (
            "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0"
        ),
        "attribution": "出典：デジタル庁",
        "modified_notice": "デジタル庁資料をもとに本プロジェクトが加工して作成",
        "artifacts": [
            {
                "logical_id": "ds-100",
                "title": "DS-100",
                "role": "guideline",
                "source_url": "https://www.digital.go.jp/assets/ds-100.pdf",
                "source_updated_at": "2026-07-15",
                "file_name": "ds-100.pdf",
                "media_type": "application/pdf",
                "sha256": "a" * 64,
                "expected_size": 10,
                "max_download_bytes": 20,
                "archive_policy": None,
            }
        ],
    }


class CorpusManifestTest(unittest.TestCase):
    """Reject unknown fields and ambiguous acquisition conditions."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.path = Path(self.temporary_directory.name) / "manifest.json"

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _load(self, payload: dict[str, object]):
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        return load_manifest(self.path)

    def test_loads_strict_official_manifest(self) -> None:
        manifest = self._load(_manifest())

        self.assertEqual(manifest.corpus_id, "digital-agency-guidelines")
        self.assertEqual(manifest.artifacts[0].logical_id, "ds-100")
        self.assertEqual(len(manifest.manifest_sha256), 64)

    def test_loads_tracked_gif_manifest_with_reviewed_archive_members(self) -> None:
        project_root = Path(__file__).resolve().parents[1]

        manifest = load_manifest(project_root / "config" / "demo-corpus-gif.json")

        self.assertEqual(
            manifest.corpus_id,
            "government-interoperability-framework",
        )
        self.assertEqual(manifest.license_name, "CC0-1.0")
        self.assertEqual(manifest.artifacts[0].expected_size, 22_246_079)
        self.assertEqual(manifest.artifacts[0].archive_policy.max_entries, 150)
        self.assertIn("", manifest.artifacts[0].archive_policy.allowed_extensions)

    def test_rejects_unreviewed_github_license_url(self) -> None:
        payload = _manifest()
        payload["license_url"] = "https://github.com/other/repository/license"

        with self.assertRaises(ManifestValidationError):
            self._load(payload)

    def test_rejects_unknown_version_field_and_duplicate_id(self) -> None:
        cases = []
        unknown_version = _manifest()
        unknown_version["schema_version"] = 2
        cases.append(unknown_version)
        unknown_field = _manifest()
        unknown_field["unexpected"] = True
        cases.append(unknown_field)
        duplicate = _manifest()
        duplicate["artifacts"] = [
            duplicate["artifacts"][0],
            dict(duplicate["artifacts"][0]),
        ]
        cases.append(duplicate)

        for payload in cases:
            with (
                self.subTest(payload=payload),
                self.assertRaises(ManifestValidationError),
            ):
                self._load(payload)

    def test_rejects_unofficial_url_path_filename_and_digest(self) -> None:
        mutations = {
            "source_url": "https://example.com/ds-100.pdf",
            "file_name": "../ds-100.pdf",
            "sha256": "NOT-A-DIGEST",
        }
        for field, value in mutations.items():
            payload = _manifest()
            payload["artifacts"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ManifestValidationError):
                self._load(payload)

    def test_requires_archive_policy_only_for_zip(self) -> None:
        pdf_with_policy = _manifest()
        pdf_with_policy["artifacts"][0]["archive_policy"] = {
            "allowed_extensions": [".docx"],
            "max_entries": 10,
            "max_member_bytes": 100,
            "max_total_bytes": 100,
            "max_compression_ratio": 20,
        }
        zip_without_policy = _manifest()
        zip_without_policy["artifacts"][0].update(
            {
                "source_url": "https://www.digital.go.jp/assets/templates.zip",
                "file_name": "templates.zip",
                "media_type": "application/zip",
            }
        )

        for payload in (pdf_with_policy, zip_without_policy):
            with (
                self.subTest(payload=payload),
                self.assertRaises(ManifestValidationError),
            ):
                self._load(payload)


if __name__ == "__main__":
    unittest.main()
