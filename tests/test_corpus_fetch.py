"""Check repeatable public downloads and preservation of the previous state after failures."""

import hashlib
import json
import unittest
from email.message import Message
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.request import HTTPRedirectHandler, Request
from zipfile import ZIP_DEFLATED, ZipFile

from rag_app.corpus_download import _OfficialRedirectHandler
from rag_app.corpus_fetch import (
    CorpusFetchError,
    CorpusIntegrityError,
    fetch_corpus,
    verify_installed_corpus,
)
from rag_app.corpus_manifest import load_manifest


class _Response(BytesIO):
    def __init__(self, content: bytes, media_type: str, url: str) -> None:
        super().__init__(content)
        self.status = 200
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = media_type
        self.headers["Content-Length"] = str(len(content))

    def geturl(self) -> str:
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        self.close()


class _Opener:
    def __init__(self, responses: dict[str, tuple[bytes, str, str]]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def open(self, request, timeout: int):
        del timeout
        self.calls.append(request.full_url)
        try:
            content, media_type, final_url = self.responses[request.full_url]
        except KeyError as error:
            raise OSError("network unavailable") from error
        return _Response(content, media_type, final_url)


class CorpusFetchTest(unittest.TestCase):
    """Keep the last complete corpus intact after a failed update."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.manifest_path = self.root / "manifest.json"
        self.destination = self.root / "corpus"
        self.pdf = b"minimal-pdf"
        archive_buffer = BytesIO()
        with ZipFile(archive_buffer, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("templates/form.docx", b"document")
        self.archive = archive_buffer.getvalue()

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _write_manifest(self, *, version: str = "v1", pdf: bytes | None = None):
        pdf_content = self.pdf if pdf is None else pdf
        payload = {
            "schema_version": 1,
            "corpus_id": "digital-agency-guidelines",
            "corpus_version": version,
            "title": "デジタル社会推進標準ガイドライン",
            "landing_page_url": (
                "https://www.digital.go.jp/resources/standard_guidelines"
            ),
            "publisher": "デジタル庁",
            "license_name": "PDL1.0",
            "license_url": (
                "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0"
            ),
            "attribution": "出典：デジタル庁",
            "modified_notice": "デジタル庁資料をもとに本プロジェクトが加工",
            "artifacts": [
                {
                    "logical_id": "ds-100",
                    "title": "DS-100",
                    "role": "guideline",
                    "source_url": "https://www.digital.go.jp/assets/ds-100.pdf",
                    "source_updated_at": "2026-07-15",
                    "file_name": "ds-100.pdf",
                    "media_type": "application/pdf",
                    "sha256": hashlib.sha256(pdf_content).hexdigest(),
                    "expected_size": len(pdf_content),
                    "max_download_bytes": 1024,
                    "archive_policy": None,
                },
                {
                    "logical_id": "templates",
                    "title": "各種テンプレート",
                    "role": "template_bundle",
                    "source_url": "https://www.digital.go.jp/assets/templates.zip",
                    "source_updated_at": "2026-07-15",
                    "file_name": "templates.zip",
                    "media_type": "application/zip",
                    "sha256": hashlib.sha256(self.archive).hexdigest(),
                    "expected_size": len(self.archive),
                    "max_download_bytes": 4096,
                    "archive_policy": {
                        "allowed_extensions": [".docx"],
                        "max_entries": 5,
                        "max_member_bytes": 1024,
                        "max_total_bytes": 2048,
                        "max_compression_ratio": 100,
                    },
                },
            ],
        }
        self.manifest_path.write_text(json.dumps(payload), encoding="utf-8")
        return load_manifest(self.manifest_path)

    def _opener(self, pdf: bytes | None = None) -> _Opener:
        pdf_content = self.pdf if pdf is None else pdf
        return _Opener(
            {
                "https://www.digital.go.jp/assets/ds-100.pdf": (
                    pdf_content,
                    "application/pdf",
                    "https://www.digital.go.jp/assets/ds-100.pdf",
                ),
                "https://www.digital.go.jp/assets/templates.zip": (
                    self.archive,
                    "application/zip",
                    "https://www.digital.go.jp/assets/templates.zip",
                ),
            }
        )

    def test_fetches_once_and_verifies_without_network(self) -> None:
        manifest = self._write_manifest()
        opener = self._opener()

        first = fetch_corpus(manifest, self.destination, opener=opener)
        second = fetch_corpus(manifest, self.destination, opener=opener)
        verified = verify_installed_corpus(manifest, self.destination)

        self.assertEqual(first.snapshot_id, second.snapshot_id)
        self.assertEqual(first.snapshot_id, verified.snapshot_id)
        self.assertEqual(len(opener.calls), 2)
        self.assertTrue((self.destination / "current/.complete").is_file())
        self.assertTrue(
            (self.destination / "current/documents/templates/form.docx").is_file()
        )

    def test_rejects_unofficial_destination_before_building_redirect_request(
        self,
    ) -> None:
        """Reject redirects outside the official host before creating a request."""
        handler = _OfficialRedirectHandler()
        request = Request("https://www.digital.go.jp/assets/ds-100.pdf")
        with patch.object(HTTPRedirectHandler, "redirect_request") as redirect:
            with self.assertRaisesRegex(CorpusFetchError, "redirect_url_not_allowed"):
                handler.redirect_request(
                    request,
                    None,
                    302,
                    "Found",
                    Message(),
                    "https://example.org/file.pdf",
                )
            redirect.assert_not_called()

    def test_rejects_redirect_outside_allowlist(self) -> None:
        manifest = self._write_manifest()
        opener = self._opener()
        content, media_type, _url = opener.responses[
            "https://www.digital.go.jp/assets/ds-100.pdf"
        ]
        opener.responses["https://www.digital.go.jp/assets/ds-100.pdf"] = (
            content,
            media_type,
            "https://example.com/stolen.pdf",
        )

        with self.assertRaises(CorpusFetchError):
            fetch_corpus(manifest, self.destination, opener=opener)
        self.assertFalse((self.destination / "current/.complete").exists())

    def test_checksum_mismatch_does_not_install_partial_corpus(self) -> None:
        manifest = self._write_manifest()
        opener = self._opener(pdf=b"different")

        with self.assertRaises(CorpusIntegrityError):
            fetch_corpus(manifest, self.destination, opener=opener)
        self.assertFalse((self.destination / "current/.complete").exists())

    def test_failed_update_preserves_previous_complete_corpus(self) -> None:
        original_manifest = self._write_manifest()
        original = fetch_corpus(
            original_manifest,
            self.destination,
            opener=self._opener(),
        )
        updated_pdf = b"updated-pdf"
        updated_manifest = self._write_manifest(version="v2", pdf=updated_pdf)
        failing_opener = _Opener({})

        with self.assertRaises(CorpusFetchError):
            fetch_corpus(
                updated_manifest,
                self.destination,
                opener=failing_opener,
            )

        receipt = json.loads(
            (self.destination / "current/corpus-receipt.json").read_text()
        )
        self.assertEqual(receipt["snapshot_id"], original.snapshot_id)
        self.assertTrue((self.destination / "current/.complete").is_file())


if __name__ == "__main__":
    unittest.main()
