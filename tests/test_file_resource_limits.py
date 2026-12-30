"""Check resource limits before expanding entire user documents."""

import base64
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from rag_app.tools.csv_core import MAX_CSV_ROWS, CsvCoreMixin
from rag_app.tools.notebook_helpers import _decode_image
from rag_app.tools.vision import MAX_PDF_PAGES, _pdf_page_images
from rag_app.tools.vision_helpers import _image_data_url
from rag_app.workspace_file_support import (
    MAX_TEXT_DOCUMENT_BYTES,
    document_support,
)


class FileResourceLimitTest(unittest.TestCase):
    def test_rejects_oversized_text_before_decoding(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "large.txt"
            with path.open("wb") as target:
                target.truncate(MAX_TEXT_DOCUMENT_BYTES + 1)

            self.assertIsNone(document_support(path))

    def test_rejects_high_ratio_office_member(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "large.docx"
            with zipfile.ZipFile(
                path,
                "w",
                compression=zipfile.ZIP_DEFLATED,
            ) as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")
                archive.writestr("word/document.xml", "0" * 2_000_000)

            self.assertIsNone(document_support(path))

    def test_rejects_csv_after_bounded_row_read(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "rows.csv"
            path.write_text(
                "value\n" + "\n".join("1" for _ in range(MAX_CSV_ROWS + 1)),
                encoding="utf-8",
            )
            record = SimpleNamespace(
                extension=".csv",
                local_path=path,
                document_id="doc_" + "a" * 32,
                title="rows.csv",
            )

            with self.assertRaisesRegex(ValueError, "行の上限"):
                CsvCoreMixin(record)

    def test_pdf_and_notebook_images_resize_without_imagemath_binary_operations(
        self,
    ) -> None:
        source = Image.new("RGB", (16, 8), "red")
        png = BytesIO()
        source.save(png, format="PNG")
        encoded = base64.b64encode(png.getvalue()).decode("ascii")

        with TemporaryDirectory() as directory:
            path = Path(directory) / "figure.pdf"
            source.save(path, format="PDF")
            # Fail if the code calls the ImageMath binary operation associated with CVE-2026-137940.
            with patch("PIL._imagingmath.binop", side_effect=AssertionError) as binary:
                pages = _pdf_page_images(path)
                self.assertEqual(len(pages), 1)
                page_number, page = pages[0]
                self.assertEqual(page_number, 1)
                with _decode_image(encoded) as notebook:
                    for image in (page, notebook):
                        url = _image_data_url(image, max_side=8, quality=80)
                        header, payload = url.split(",", 1)
                        self.assertEqual(header, "data:image/jpeg;base64")
                        with Image.open(BytesIO(base64.b64decode(payload))) as resized:
                            self.assertEqual(resized.size, (8, 4))
                binary.assert_not_called()

    def test_rejects_pdf_page_count_before_image_decode(self) -> None:
        pages = [_PageThatMustNotDecode() for _ in range(MAX_PDF_PAGES + 1)]
        with patch("rag_app.tools.vision.PdfReader") as reader:
            reader.return_value.pages = pages
            with self.assertRaisesRegex(ValueError, "pageの上限"):
                _pdf_page_images(Path("never-opened.pdf"))


class _PageThatMustNotDecode:
    @property
    def images(self):
        raise AssertionError("page上限の確認前に画像をdecodeしました")


if __name__ == "__main__":
    unittest.main()
