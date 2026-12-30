"""Check vector index reuse and safe replacement by document version."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from langchain_core.embeddings import Embeddings

from rag_app.index_manager import build_index_fingerprint, get_vector_store
from rag_app.workspace_discovery import discover_workspace
from tests.workspace_fixtures import write_demo_pdf


class FakeEmbeddings(Embeddings):
    """Observe the index lifecycle without external APIs."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.document_calls = 0

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.document_calls += 1
        if self.fail:
            raise RuntimeError("embedding failed")
        return [[float(index), 1.0] for index, _text in enumerate(texts)]

    def embed_query(self, text: str) -> list[float]:
        return [0.0, 1.0]


class IndexManagerTest(unittest.TestCase):
    """Switch snapshots while protecting the previous complete index."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name).resolve()
        self.demo_root = self.root / "demo" / "current"
        self.user_root = self.root / "user"
        self.user_root.mkdir(parents=True)
        self.manifest = write_demo_pdf(self.demo_root)
        self.index_directory = self.root / "index"
        # The minimal PDF fixture checks the container only. Test the index itself
        # with user text that does not require a parser.
        (self.user_root / "manual.txt").write_text(
            "public index document",
            encoding="utf-8",
        )
        self.snapshot = discover_workspace(
            self.manifest,
            self.demo_root,
            self.user_root,
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_recursive_baseline_keeps_the_application_index(self) -> None:
        from rag_app.document_loading import CHUNKING_VERSION, RECURSIVE_VERSION
        from rag_app.index_manager import index_path
        from rag_app.index_state import index_matches

        for version in (CHUNKING_VERSION, RECURSIVE_VERSION):
            get_vector_store(
                self.snapshot,
                index_directory=self.index_directory,
                embeddings=FakeEmbeddings(),
                chunking_version=version,
            )
        for version in (CHUNKING_VERSION, RECURSIVE_VERSION):
            self.assertTrue(
                index_matches(
                    index_path(self.index_directory, version),
                    build_index_fingerprint(
                        self.snapshot.snapshot_id, chunking_version=version
                    ),
                )
            )

    def test_fingerprint_covers_snapshot_and_versions(self) -> None:
        base = build_index_fingerprint(self.snapshot.snapshot_id)

        self.assertNotEqual(
            base.fingerprint,
            build_index_fingerprint("snap_" + "f" * 64).fingerprint,
        )
        self.assertNotEqual(
            base.fingerprint,
            build_index_fingerprint(
                self.snapshot.snapshot_id,
                chunking_version="different",
            ).fingerprint,
        )

    def test_same_fingerprint_loads_without_reembedding_documents(self) -> None:
        first_embeddings = FakeEmbeddings()
        get_vector_store(
            self.snapshot,
            index_directory=self.index_directory,
            embeddings=first_embeddings,
        )
        second_embeddings = FakeEmbeddings(fail=True)

        store = get_vector_store(
            self.snapshot,
            index_directory=self.index_directory,
            embeddings=second_embeddings,
        )

        self.assertEqual(first_embeddings.document_calls, 1)
        self.assertEqual(second_embeddings.document_calls, 0)
        self.assertGreater(len(store._documents), 0)

    def test_snapshot_change_rebuilds_index(self) -> None:
        get_vector_store(
            self.snapshot,
            index_directory=self.index_directory,
            embeddings=FakeEmbeddings(),
        )
        (self.user_root / "added.txt").write_text("new document", encoding="utf-8")
        changed = discover_workspace(self.manifest, self.demo_root, self.user_root)
        embeddings = FakeEmbeddings()

        get_vector_store(
            changed,
            index_directory=self.index_directory,
            embeddings=embeddings,
        )

        state = json.loads(
            (self.index_directory / "index-state.json").read_text(encoding="utf-8")
        )
        self.assertEqual(embeddings.document_calls, 1)
        self.assertEqual(state["snapshot_id"], changed.snapshot_id)

    def test_failed_rebuild_preserves_previous_complete_index(self) -> None:
        get_vector_store(
            self.snapshot,
            index_directory=self.index_directory,
            embeddings=FakeEmbeddings(),
        )
        previous_state = (self.index_directory / "index-state.json").read_bytes()
        previous_marker = (self.index_directory / ".complete").read_bytes()
        (self.user_root / "added.txt").write_text("new document", encoding="utf-8")
        changed = discover_workspace(self.manifest, self.demo_root, self.user_root)

        with self.assertRaisesRegex(RuntimeError, "embedding failed"):
            get_vector_store(
                changed,
                index_directory=self.index_directory,
                embeddings=FakeEmbeddings(fail=True),
            )

        self.assertEqual(
            (self.index_directory / "index-state.json").read_bytes(),
            previous_state,
        )
        self.assertEqual(
            (self.index_directory / ".complete").read_bytes(),
            previous_marker,
        )
        self.assertFalse(
            any(
                path.name.startswith(".index.building-") for path in self.root.iterdir()
            )
        )

    def test_failed_install_restores_old_index_and_allows_retry(self) -> None:
        """Restore all files after installation fails following backup and allow a rebuild."""
        get_vector_store(
            self.snapshot,
            index_directory=self.index_directory,
            embeddings=FakeEmbeddings(),
        )
        previous = {
            path.name: path.read_bytes() for path in self.index_directory.iterdir()
        }
        (self.user_root / "added.txt").write_text("new document", encoding="utf-8")
        changed = discover_workspace(self.manifest, self.demo_root, self.user_root)
        original_replace = Path.replace

        def fail_install(source: Path, target: Path) -> Path:
            if (
                source.name.startswith(".index.building-")
                and target == self.index_directory
            ):
                raise OSError("synthetic install failure")
            return original_replace(source, target)

        with patch.object(Path, "replace", new=fail_install):
            with self.assertRaisesRegex(OSError, "synthetic install failure"):
                get_vector_store(
                    changed,
                    index_directory=self.index_directory,
                    embeddings=FakeEmbeddings(),
                )

        self.assertEqual(
            {path.name: path.read_bytes() for path in self.index_directory.iterdir()},
            previous,
        )
        self.assertFalse(
            any(path.name.startswith(".index.") for path in self.root.iterdir())
        )
        restored_embeddings = FakeEmbeddings(fail=True)
        get_vector_store(
            self.snapshot,
            index_directory=self.index_directory,
            embeddings=restored_embeddings,
        )
        self.assertEqual(restored_embeddings.document_calls, 0)

        get_vector_store(
            changed, index_directory=self.index_directory, embeddings=FakeEmbeddings()
        )
        state = json.loads(
            (self.index_directory / "index-state.json").read_text(encoding="utf-8")
        )
        self.assertEqual(state["snapshot_id"], changed.snapshot_id)


if __name__ == "__main__":
    unittest.main()
