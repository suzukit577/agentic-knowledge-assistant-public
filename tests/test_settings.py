"""Check default document paths and environment overrides."""

import importlib
import unittest
from pathlib import Path
from unittest import mock

from rag_app import settings


class SettingsTest(unittest.TestCase):
    """Resolve relative settings from the project root regardless of the working directory."""

    def tearDown(self) -> None:
        importlib.reload(settings)

    def test_loads_project_env_without_overriding_process_environment(self) -> None:
        """Read local settings while preserving explicit CI and shell values."""

        with mock.patch("dotenv.load_dotenv") as load_dotenv:
            configured = importlib.reload(settings)

        load_dotenv.assert_called_once_with(
            configured.ROOT / ".env",
            override=False,
        )

    def test_uses_generic_workspace_defaults(self) -> None:
        self.assertEqual(settings.DEMO_CORPUS_ID, "digital-agency-guidelines")
        self.assertEqual(
            settings.DOCUMENTS_DIR,
            settings.ROOT / "data" / "documents",
        )
        self.assertEqual(
            settings.DEMO_DOCUMENTS_DIR,
            settings.DOCUMENTS_DIR / "demo" / "digital-agency-guidelines",
        )
        self.assertEqual(settings.USER_DOCUMENTS_DIR, settings.DOCUMENTS_DIR / "user")
        self.assertEqual(settings.INDEX_DIR, settings.ROOT / "cache" / "vector-index")

    def test_selects_registered_gif_corpus_from_environment(self) -> None:
        with mock.patch.dict(
            "os.environ",
            {"RAG_DEMO_CORPUS": "government-interoperability-framework"},
        ):
            configured = importlib.reload(settings)

        self.assertEqual(
            configured.DEMO_MANIFEST_PATH.name,
            "demo-corpus-gif.json",
        )
        self.assertEqual(
            configured.DEMO_DOCUMENTS_DIR.name,
            "government-interoperability-framework",
        )

    def test_rejects_unknown_corpus_environment_value(self) -> None:
        with (
            mock.patch.dict("os.environ", {"RAG_DEMO_CORPUS": "../unknown"}),
            self.assertRaisesRegex(ValueError, "demo_corpus_unknown"),
        ):
            importlib.reload(settings)

    def test_resolves_relative_environment_paths_from_project_root(self) -> None:
        with mock.patch.dict(
            "os.environ",
            {
                "RAG_DOCUMENT_ROOT": "local/documents",
                "RAG_INDEX_ROOT": "local/index",
            },
        ):
            configured = importlib.reload(settings)

        self.assertEqual(configured.DOCUMENTS_DIR, settings.ROOT / "local/documents")
        self.assertEqual(configured.INDEX_DIR, settings.ROOT / "local/index")
        self.assertTrue(configured.DOCUMENTS_DIR.is_absolute())
        self.assertTrue(configured.INDEX_DIR.is_absolute())

    def test_keeps_absolute_environment_paths(self) -> None:
        absolute = Path("/tmp/agentic-knowledge-assistant-documents")
        with mock.patch.dict("os.environ", {"RAG_DOCUMENT_ROOT": str(absolute)}):
            configured = importlib.reload(settings)

        self.assertEqual(configured.DOCUMENTS_DIR, absolute.resolve())


if __name__ == "__main__":
    unittest.main()
