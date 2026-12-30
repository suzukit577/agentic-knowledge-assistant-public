"""Compress images, assemble candidate pages and parse JSON for vision analysis."""

import base64
import json
import re
from io import BytesIO

from PIL import Image

MAX_PDF_CANDIDATES = 3

# Limit image sizes and candidate counts to bound the payload per question.


def _image_data_url(
    image: Image.Image,
    max_side: int,
    quality: int,
    upscale: bool = False,
) -> str:
    """Resize a page image within the requested limit and return a JPEG data URL."""

    resized = image.copy()
    if upscale and max(resized.size) < max_side:
        scale = max_side / max(resized.size)
        resized = resized.resize(
            (
                round(resized.width * scale),
                round(resized.height * scale),
            ),
            Image.Resampling.LANCZOS,
        )
    resized.thumbnail((max_side, max_side))
    buffer = BytesIO()
    resized.save(buffer, format="JPEG", quality=quality, optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def _analysis_image_data_url(image: Image.Image) -> str:
    return _image_data_url(
        image.convert("RGB"),
        max_side=2048,
        quality=90,
        upscale=True,
    )


def _candidate_page_numbers(value: object, page_numbers: set[int]) -> list[int]:
    """Keep only distinct, existing page candidates from the low-resolution index up to the fixed cap."""

    if not isinstance(value, list) or not value:
        raise ValueError("Visionが根拠page候補を選択できませんでした")
    candidates = []
    for page_number in value:
        if (
            type(page_number) is not int
            or page_number not in page_numbers
            or page_number in candidates
        ):
            raise ValueError("Visionが不正な根拠page候補を返しました")
        candidates.append(page_number)
    if len(candidates) > MAX_PDF_CANDIDATES:
        raise ValueError(
            f"Visionの根拠page候補が{MAX_PDF_CANDIDATES}件の上限を超えています"
        )
    return candidates


def _candidate_page_content(
    question: str,
    pages: list[tuple[int, Image.Image]],
) -> list[dict]:
    """Compare full-page images at high resolution after low-resolution selection."""

    content = [
        {
            "type": "text",
            "text": (
                f"# 質問\n{question}\n\n以下は低解像度索引で選ばれた候補pageです。"
            ),
        }
    ]
    for page_number, image in pages:
        content.extend(
            [
                {"type": "text", "text": f"PAGE {page_number}"},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": _image_data_url(
                            image,
                            max_side=2048,
                            quality=90,
                            upscale=True,
                        ),
                        "detail": "high",
                    },
                },
            ]
        )
    return content


def _selected_page_content(
    question: str,
    page_number: int,
    image: Image.Image,
) -> list[dict]:
    """Include the whole page and enlarged left and right views to help identify small formatting details."""

    width, height = image.size
    overlap = max(1, width // 12)
    middle = width // 2
    views = [
        ("page全体", image),
        ("左側の拡大", image.crop((0, 0, middle + overlap, height))),
        ("右側の拡大", image.crop((middle - overlap, 0, width, height))),
    ]
    content = [
        {
            "type": "text",
            "text": (
                f"# 質問\n{question}\n\n# PAGE {page_number}\n"
                "以下は同じpageの全体画像と左右の拡大画像です。"
            ),
        }
    ]
    for label, view in views:
        content.extend(
            [
                {"type": "text", "text": label},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": _image_data_url(
                            view,
                            max_side=2048,
                            quality=90,
                            upscale=True,
                        ),
                        "detail": "high",
                    },
                },
            ]
        )
    return content


def _parse_json_response(content: object) -> dict:
    if isinstance(content, list):
        content = "".join(
            str(block.get("text", "")) for block in content if isinstance(block, dict)
        )
    if not isinstance(content, str):
        return {}
    text = content.strip()
    if text.startswith("```") and text.endswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return result if isinstance(result, dict) else {}
