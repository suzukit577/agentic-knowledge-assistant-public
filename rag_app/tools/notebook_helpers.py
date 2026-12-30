"""Extract and sanitize data saved in notebooks."""

import base64
import re
import unicodedata
from io import BytesIO

from PIL import Image

# Redact local paths in stored output before sending it to the provider.


def _source_text(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else str(source)


def _cell_output_text(cell: dict) -> str:
    blocks = []
    for output in cell.get("outputs", []):
        stream_text = output.get("text")
        if stream_text:
            blocks.append(
                "".join(stream_text)
                if isinstance(stream_text, list)
                else str(stream_text)
            )
        data = output.get("data", {})
        for mime in ("text/plain", "text/markdown"):
            value = data.get(mime)
            if value:
                blocks.append("".join(value) if isinstance(value, list) else str(value))
        if output.get("output_type") == "error":
            blocks.append(f"{output.get('ename', 'Error')}: {output.get('evalue', '')}")
    return "\n".join(blocks)


def _decode_image(value) -> Image.Image:
    encoded = "".join(value) if isinstance(value, list) else str(value)
    try:
        return Image.open(BytesIO(base64.b64decode(encoded)))
    except (ValueError, OSError) as error:
        raise ValueError("Notebookの保存済み画像を読み込めませんでした") from error


def _embedded_image_id(
    notebook_id: str,
    cell_number: int,
    output_number: int,
) -> str:
    return f"{notebook_id}_cell_{cell_number:03d}_output_{output_number:03d}"


def _query_terms(query: str) -> list[str]:
    terms = [
        _normalize(term).casefold()
        for term in re.split(r"[\s、,;/／「」『』]+", query)
        if len(_normalize(term).strip()) >= 2
    ]
    return list(dict.fromkeys(terms))


def _sanitize_saved_text(text: str) -> str:
    text = re.sub(
        r"[A-Za-z]:\\(?:[^\\\s]+\\)*[^\\\s]+",
        "<saved-path>",
        text,
    )
    return re.sub(
        r"(?<!\w)/(?:[^/\s]+/)+[^/\s]+",
        "<saved-path>",
        text,
    )


def _tool_result(operation) -> dict:
    try:
        return operation()
    # Map notebook and Pillow exceptions to stable tool errors.
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "error": str(error)}


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value)
