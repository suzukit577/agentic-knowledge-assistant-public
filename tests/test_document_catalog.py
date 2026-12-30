"""Check that the catalog API returns only permitted fields from the snapshot."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.document_catalog import create_document_catalog
from rag_app.workspace_discovery import discover_workspace
from tests.workspace_fixtures import write_demo_pdf


class DocumentCatalogTest(unittest.TestCase):
    """Check filtering, pagination and path exclusion in the catalog."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name).resolve()
        demo_root = self.root / "demo" / "current"
        user_root = self.root / "user"
        user_root.mkdir(parents=True)
        (user_root / "部門資料.md").write_text("# 業務手順", encoding="utf-8")
        manifest = write_demo_pdf(demo_root)
        self.snapshot = discover_workspace(manifest, demo_root, user_root)
        self.catalog = create_document_catalog(self.snapshot)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_lists_stable_public_metadata_without_paths(self) -> None:
        page = self.catalog.list_documents(limit=10)

        self.assertEqual(page.total, 2)
        self.assertEqual(
            self.catalog.collections,
            ("public-guide", "user-documents"),
        )
        self.assertNotIn(str(self.root), repr(page))
        self.assertFalse(hasattr(page.items[0], "local_path"))
        self.assertFalse(hasattr(page.items[0], "sha256"))

    def test_filters_by_query_collection_and_role(self) -> None:
        official = self.catalog.list_documents(
            query="公開",
            collection="public-guide",
            role="guideline",
            limit=10,
        )
        user = self.catalog.list_documents(
            query="部門",
            collection="user-documents",
            role="user_document",
            limit=10,
        )

        self.assertEqual([item.title for item in official.items], ["公開ガイド"])
        self.assertEqual([item.title for item in user.items], ["部門資料.md"])

    def test_validates_page_bounds(self) -> None:
        with self.assertRaises(ValueError):
            self.catalog.list_documents(limit=0)
        with self.assertRaises(ValueError):
            self.catalog.list_documents(offset=-1)


if __name__ == "__main__":
    unittest.main()
