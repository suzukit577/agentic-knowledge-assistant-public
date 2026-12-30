"""Prevent public corpus IDs from resolving to arbitrary paths."""

import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from rag_app.corpus_registry import (
    DEFAULT_CORPUS_ID,
    CorpusSelectionError,
    available_corpus_ids,
    load_registered_manifest,
    resolve_corpus,
)
from scripts.fetch_demo_corpus import parse_args


class CorpusRegistryTest(unittest.TestCase):
    """Check default and GIF selections, unknown IDs and manifest mismatches."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name).resolve()
        self.documents = self.root / "documents"

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_resolves_default_and_gif_to_separate_fixed_roots(self) -> None:
        default = resolve_corpus(
            DEFAULT_CORPUS_ID,
            project_root=self.root,
            documents_root=self.documents,
        )
        gif = resolve_corpus(
            "government-interoperability-framework",
            project_root=self.root,
            documents_root=self.documents,
        )

        self.assertEqual(default.manifest_path.name, "demo-corpus.json")
        self.assertEqual(gif.manifest_path.name, "demo-corpus-gif.json")
        self.assertNotEqual(default.installation_root, gif.installation_root)
        self.assertEqual(
            available_corpus_ids(),
            (
                "digital-agency-guidelines",
                "government-interoperability-framework",
            ),
        )

    def test_rejects_unknown_id_without_treating_it_as_path(self) -> None:
        with self.assertRaisesRegex(CorpusSelectionError, "demo_corpus_unknown"):
            resolve_corpus(
                "../../private",
                project_root=self.root,
                documents_root=self.documents,
            )

    def test_rejects_manifest_registered_under_wrong_id(self) -> None:
        registration = resolve_corpus(
            DEFAULT_CORPUS_ID,
            project_root=self.root,
            documents_root=self.documents,
        )
        with (
            mock.patch(
                "rag_app.corpus_registry.load_manifest",
                return_value=SimpleNamespace(corpus_id="different-corpus"),
            ),
            self.assertRaisesRegex(
                CorpusSelectionError,
                "demo_corpus_manifest_mismatch",
            ),
        ):
            load_registered_manifest(registration)

    def test_fetch_cli_accepts_only_registered_corpus_ids(self) -> None:
        args = parse_args(
            ["--corpus", "government-interoperability-framework", "--verify-only"]
        )

        self.assertEqual(args.corpus, "government-interoperability-framework")
        self.assertTrue(args.verify_only)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            parse_args(["--corpus", "../manifest.json"])


if __name__ == "__main__":
    unittest.main()
