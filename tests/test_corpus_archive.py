"""Check that template extraction stays within the designated directory."""

import stat
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from rag_app.corpus_archive import (
    UnsafeArchiveError,
    _validated_members,
    extract_archive,
)
from rag_app.corpus_manifest import ArchivePolicy


class CorpusArchiveTest(unittest.TestCase):
    """Reject unsafe paths, symlinks and excessive expansion before extraction."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.archive = self.root / "templates.zip"
        self.destination = self.root / "documents"
        self.policy = ArchivePolicy(
            allowed_extensions=(".docx", ".xlsx", ".pptx"),
            max_entries=3,
            max_member_bytes=128,
            max_total_bytes=256,
            max_compression_ratio=20,
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _write_zip(self, members: list[tuple[ZipInfo | str, bytes]]) -> None:
        with ZipFile(self.archive, "w", compression=ZIP_DEFLATED) as archive:
            for name, content in members:
                archive.writestr(name, content)

    def test_extracts_regular_allowlisted_files_and_strips_common_root(self) -> None:
        self._write_zip(
            [
                ("templates/requirements/form.docx", b"docx"),
                ("templates/procurement/table.xlsx", b"xlsx"),
            ]
        )

        extracted = extract_archive(self.archive, self.destination, self.policy)

        self.assertEqual(
            tuple(item.relative_path.as_posix() for item in extracted),
            ("procurement/table.xlsx", "requirements/form.docx"),
        )
        self.assertEqual(
            (self.destination / "requirements/form.docx").read_bytes(),
            b"docx",
        )

    def test_extracts_reviewed_extensionless_license(self) -> None:
        policy = ArchivePolicy(
            allowed_extensions=("", ".md"),
            max_entries=3,
            max_member_bytes=128,
            max_total_bytes=256,
            max_compression_ratio=20,
        )
        self._write_zip(
            [
                ("GIF-2.3/license", b"CC0-1.0"),
                ("GIF-2.3/README.md", b"GIF"),
            ]
        )

        extracted = extract_archive(self.archive, self.destination, policy)

        self.assertEqual(
            tuple(item.relative_path.as_posix() for item in extracted),
            ("README.md", "license"),
        )

    def test_rejects_traversal_absolute_and_unsupported_members(self) -> None:
        for name in ("../outside.docx", "/absolute.docx", "templates/readme.exe"):
            with self.subTest(name=name):
                self._write_zip([(name, b"content")])
                with self.assertRaises(UnsafeArchiveError):
                    extract_archive(self.archive, self.destination, self.policy)

    def test_rejects_symlink_and_encrypted_member(self) -> None:
        symlink = ZipInfo("templates/link.docx")
        symlink.create_system = 3
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        self._write_zip([(symlink, b"target")])
        with self.assertRaises(UnsafeArchiveError):
            extract_archive(self.archive, self.destination, self.policy)

        # Pass the flag directly to validation because the standard ZIP writer clears the encryption flag.
        encrypted = ZipInfo("templates/secret.docx")
        encrypted.flag_bits |= 0x1
        encrypted.file_size = 6
        encrypted.compress_size = 6
        with self.assertRaises(UnsafeArchiveError):
            _validated_members([encrypted], self.policy)

    def test_rejects_entry_size_total_size_and_ratio_limits(self) -> None:
        cases = [
            [(f"templates/{index}.docx", b"x") for index in range(4)],
            [("templates/large.docx", b"x" * 129)],
            [
                ("templates/one.docx", b"x" * 128),
                ("templates/two.docx", b"y" * 128),
                ("templates/three.docx", b"z"),
            ],
            [("templates/compressed.docx", BytesIO(b"0" * 128).getvalue())],
        ]

        for index, members in enumerate(cases):
            with self.subTest(index=index):
                self._write_zip(members)
                with self.assertRaises(UnsafeArchiveError):
                    extract_archive(self.archive, self.destination, self.policy)


if __name__ == "__main__":
    unittest.main()
