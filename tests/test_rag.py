"""Check snapshot loading and metadata retention across chunking."""

import csv
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook
from pptx import Presentation

from rag_app.document_loading import load_and_split_snapshot
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)


class DocumentLoadingTest(unittest.TestCase):
    """Exclude internal paths and metadata from other snapshots from the index."""

    def test_chunks_only_snapshot_documents_with_public_provenance(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "manual.txt"
            path.write_text("A" * 2500, encoding="utf-8")
            snapshot_id = "snap_" + "a" * 64
            record = DocumentRecord(
                document_id="doc_" + "b" * 64,
                snapshot_id=snapshot_id,
                local_path=path,
                relative_path=Path("user/manual.txt"),
                title="manual.txt",
                collection="user-documents",
                role="user_document",
                extension=".txt",
                media_type="text/plain",
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                capabilities=frozenset(
                    {
                        DocumentCapability.SEMANTIC_SEARCH,
                        DocumentCapability.TEXT_INSPECTION,
                    }
                ),
            )
            snapshot = DocumentWorkspaceSnapshot(
                snapshot_id=snapshot_id,
                created_at="2026-10-04T00:00:00Z",
                documents=(record,),
                user_root_fingerprint="c" * 64,
            )

            chunks = load_and_split_snapshot(snapshot)

            self.assertGreater(len(chunks), 1)
            allowed = {
                "document_id",
                "snapshot_id",
                "title",
                "collection",
                "role",
                "extension",
                "publisher",
                "source_url",
                "license_name",
                "license_url",
            }
            for chunk in chunks:
                self.assertEqual(set(chunk.metadata), allowed)
                self.assertEqual(chunk.metadata["document_id"], record.document_id)
                self.assertEqual(chunk.metadata["snapshot_id"], snapshot_id)
                self.assertNotIn(str(root), repr(chunk.metadata))

    def test_ignores_non_semantic_documents(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            image = root / "diagram.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\n")
            snapshot_id = "snap_" + "a" * 64
            record = DocumentRecord(
                document_id="doc_" + "b" * 64,
                snapshot_id=snapshot_id,
                local_path=image,
                relative_path=Path("user/diagram.png"),
                title="diagram.png",
                collection="user-documents",
                role="user_document",
                extension=".png",
                media_type="image/png",
                sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                capabilities=frozenset({DocumentCapability.IMAGE_INSPECTION}),
            )
            snapshot = DocumentWorkspaceSnapshot(
                snapshot_id=snapshot_id,
                created_at="2026-10-04T00:00:00Z",
                documents=(record,),
                user_root_fingerprint="c" * 64,
            )

            self.assertEqual(load_and_split_snapshot(snapshot), [])

    def test_builds_bounded_search_profiles_for_csv_and_excel(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            csv_path = root / "metrics.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(["部門", "処理時間"])
                writer.writerow(["窓口", 12])

            xlsx_path = root / "risks.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "リスク管理簿"
            sheet.append(["想定リスク", "発生確率", "担当"])
            sheet.append(["納期遅延", "中", "PMO"])
            workbook.save(xlsx_path)
            workbook.close()

            snapshot_id = "snap_" + "d" * 64
            records = tuple(
                DocumentRecord(
                    document_id="doc_" + character * 64,
                    snapshot_id=snapshot_id,
                    local_path=path,
                    relative_path=Path("user") / path.name,
                    title=path.name,
                    collection="user-documents",
                    role="user_document",
                    extension=path.suffix,
                    media_type="text/csv"
                    if path.suffix == ".csv"
                    else "application/xlsx",
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    capabilities=frozenset(
                        {
                            DocumentCapability.SEMANTIC_SEARCH,
                            DocumentCapability.TABLE_ANALYSIS,
                        }
                    ),
                )
                for path, character in ((csv_path, "e"), (xlsx_path, "f"))
            )
            snapshot = DocumentWorkspaceSnapshot(
                snapshot_id=snapshot_id,
                created_at="2026-10-05T00:00:00Z",
                documents=records,
                user_root_fingerprint="a" * 64,
            )

            chunks = load_and_split_snapshot(snapshot)
            text = "\n".join(chunk.page_content for chunk in chunks)

            self.assertIn("処理時間", text)
            self.assertIn("リスク管理簿", text)
            self.assertIn("発生確率", text)
            self.assertTrue(
                all(str(root) not in repr(chunk.metadata) for chunk in chunks)
            )

    def test_builds_powerpoint_profile_without_optional_unstructured_stack(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "service-design.pptx"
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[5])
            slide.shapes.title.text = "利用者調査"
            textbox = slide.shapes.add_textbox(0, 0, 1_000_000, 500_000)
            textbox.text = "仮説をインタビューで検証する"
            presentation.save(path)
            snapshot_id = "snap_" + "a" * 64
            record = DocumentRecord(
                document_id="doc_" + "b" * 64,
                snapshot_id=snapshot_id,
                local_path=path,
                relative_path=Path("user/service-design.pptx"),
                title=path.name,
                collection="user-documents",
                role="user_document",
                extension=".pptx",
                media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                capabilities=frozenset(
                    {
                        DocumentCapability.SEMANTIC_SEARCH,
                        DocumentCapability.TEXT_INSPECTION,
                    }
                ),
            )
            snapshot = DocumentWorkspaceSnapshot(
                snapshot_id=snapshot_id,
                created_at="2026-10-05T00:00:00Z",
                documents=(record,),
                user_root_fingerprint="c" * 64,
            )

            chunks = load_and_split_snapshot(snapshot)

            self.assertEqual(len(chunks), 1)
            self.assertIn("利用者調査", chunks[0].page_content)
            self.assertIn("インタビュー", chunks[0].page_content)
            self.assertEqual(chunks[0].metadata["slide_number"], 1)
            self.assertNotIn(str(root), repr(chunks[0].metadata))


if __name__ == "__main__":
    unittest.main()
