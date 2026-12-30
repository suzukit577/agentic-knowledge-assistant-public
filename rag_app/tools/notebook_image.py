"""Supply only the necessary context when analyzing PNGs and saved notebook images."""

import re

from PIL import Image

from rag_app.tools.notebook_helpers import (
    _cell_output_text,
    _decode_image,
    _sanitize_saved_text,
    _source_text,
)
from rag_app.workspace_file_support import verify_document_version

MAX_SOURCE_CHARS = 4_000
MAX_OUTPUT_CHARS = 6_000
EMBEDDED_IMAGE_PATTERN = re.compile(
    r"^(doc_[0-9a-f]{32,64})_cell_(\d{3})_output_(\d{3})$"
)


class NotebookImageMixin:
    """Send one selected image and only explicitly chosen cells to the external model."""

    def analyze_image(
        self,
        image_id: str,
        context_notebook_id: str,
        context_cell_numbers: list[int],
    ) -> dict:
        if self.image_analyzer is None:
            raise ValueError("画像解析機能がありません")
        image, document_id, title, locator = self._image(image_id)
        context = ""
        # Send only the user-selected cells to the external model.
        if context_notebook_id:
            record = self._notebook(context_notebook_id)
            cells = self._cells(record)
            if len(set(context_cell_numbers)) != len(context_cell_numbers):
                raise ValueError("context_cell_numbersに重複があります")
            blocks = []
            for cell_number in context_cell_numbers:
                if not 0 <= cell_number < len(cells):
                    raise ValueError("context_cell_numbersが範囲外です")
                cell = cells[cell_number]
                blocks.append(
                    f"[{record.title} cell {cell_number}]\n"
                    f"SOURCE:\n{_sanitize_saved_text(_source_text(cell))[:MAX_SOURCE_CHARS]}\n"
                    f"OUTPUT:\n{_sanitize_saved_text(_cell_output_text(cell))[:MAX_OUTPUT_CHARS]}"
                )
            context = "\n\n".join(blocks)
        elif context_cell_numbers:
            raise ValueError("context_cell_numbersにはcontext_notebook_idが必要です")
        result = self.image_analyzer(image, locator, context)
        if not isinstance(result, dict) or not result.get("answer"):
            raise ValueError("選択画像から回答根拠を取得できませんでした")
        return {
            "ok": True,
            "image_id": image_id,
            "document_id": document_id,
            "title": title,
            "locator": locator,
            **result,
        }

    def _image(self, image_id: str) -> tuple[Image.Image, str, str, str]:
        external = self.images_by_id.get(image_id)
        if external is not None:
            verify_document_version(self.snapshot.resolve(image_id))
            try:
                image = Image.open(external.path).convert("RGB")
            except (OSError, ValueError) as error:
                raise ValueError("PNG画像を読み込めませんでした") from error
            return image, external.image_id, external.title, external.title

        matched = EMBEDDED_IMAGE_PATTERN.fullmatch(image_id)
        if matched is None:
            raise ValueError(f"未知のimage_idです: {image_id}")
        notebook_id, cell_text, output_text = matched.groups()
        record = self._notebook(notebook_id)
        cells = self._cells(record)
        cell_number = int(cell_text)
        output_number = int(output_text)
        if not 0 <= cell_number < len(cells):
            raise ValueError("image_idのcell番号が範囲外です")
        outputs = cells[cell_number].get("outputs", [])
        if not 0 <= output_number < len(outputs):
            raise ValueError("image_idのoutput番号が範囲外です")
        image_values = [
            value
            for mime, value in outputs[output_number].get("data", {}).items()
            if mime.startswith("image/")
        ]
        if len(image_values) != 1:
            raise ValueError("image_idに対応する画像を一意に取得できません")
        image = _decode_image(image_values[0]).convert("RGB")
        locator = f"{record.title} cell {cell_number} output {output_number}"
        return image, record.notebook_id, record.title, locator
