"""Select PDF page images in stages and read them with OpenAI vision."""

from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from PIL import Image
from pypdf import PdfReader

from rag_app.tools.vision_analysis import AnalysisImageAnalyzer
from rag_app.tools.vision_helpers import (
    _candidate_page_content,
    _candidate_page_numbers,
    _image_data_url,
    _parse_json_response,
    _selected_page_content,
)

MAX_PDF_PAGES = 20
MAX_PDF_CANDIDATES = 3


# Keep the PDF class in the public module so tests can replace page extraction.
class PdfPageVisionAnalyzer:
    """Shortlist pages from image-based PDFs and read one after high-resolution comparison."""

    def __init__(self, model, question: str):
        # Use the Responses API for image input by cloning the model only for the two PDF vision calls.
        # Preserve the model settings used by the regular tool-calling agent.
        self.model = (
            model.model_copy(update={"use_responses_api": True})
            if hasattr(model, "model_copy")
            else model
        )
        self.question = question

    def analyze(self, path: Path) -> dict:
        pages = _pdf_page_images(path)
        if not pages:
            raise ValueError("PDFに解析可能なpage画像がありません")

        page_numbers = {page_number for page_number, _ in pages}
        page_index = [{"type": "text", "text": f"# 質問\n{self.question}"}]
        for page_number, image in pages:
            page_index.extend(
                [
                    {"type": "text", "text": f"PAGE {page_number}"},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": _image_data_url(image, max_side=768, quality=70),
                            "detail": "low",
                        },
                    },
                ]
            )
        selection = self.model.invoke(
            [
                SystemMessage(
                    content=(
                        "PDF page選択器です。各PAGE番号直後の低解像度画像を確認し、"
                        "質問に答える根拠がありそうなpageを関連度順に最大3つ選び、"
                        '{"page_numbers": [1, 2], "reason": "選択理由"}のJSONだけを'
                        "返してください。候補が3つ未満なら存在する候補だけを返します。"
                    )
                ),
                HumanMessage(content=page_index),
            ]
        )
        selected = _parse_json_response(selection.content)
        candidate_page_numbers = _candidate_page_numbers(
            selected.get("page_numbers"),
            page_numbers,
        )
        candidate_pages = [
            (number, image)
            for number, image in pages
            if number in candidate_page_numbers
        ]
        candidate_pages.sort(key=lambda item: candidate_page_numbers.index(item[0]))

        comparison = self.model.invoke(
            [
                SystemMessage(
                    content=(
                        "PDF根拠page比較器です。低解像度索引で選ばれた候補を"
                        "高解像度で比較し、質問へ直接答える根拠が最も明確なpageを"
                        "1つ選んでください。次のJSONだけを返します。"
                        '{"page_number": 1, "reason": "比較理由"}'
                    )
                ),
                HumanMessage(
                    content=_candidate_page_content(
                        self.question,
                        candidate_pages,
                    )
                ),
            ]
        )
        compared = _parse_json_response(comparison.content)
        page_number = compared.get("page_number")
        if type(page_number) is not int or page_number not in candidate_page_numbers:
            raise ValueError("Visionが候補から根拠pageを一意に選択できませんでした")

        selected_image = next(image for number, image in pages if number == page_number)
        answer_response = self.model.invoke(
            [
                SystemMessage(
                    content=(
                        "選択されたPDF page画像だけを根拠に回答してください。"
                        "マーカー、文字色、表の行・列、見出しとの位置関係も画像から"
                        "確認し、推測しません。書式を問う質問では、page内の候補を"
                        "左上から右下まで一つずつ列挙してから書式を比較し、該当項目を"
                        "漏れなく回答します。複数列や括弧内の複数語も別々に確認します。"
                        "次のJSONだけを返します。"
                        '{"answer": "回答", "reason": "page内の視覚的根拠"}'
                    )
                ),
                HumanMessage(
                    content=_selected_page_content(
                        self.question,
                        page_number,
                        selected_image,
                    )
                ),
            ]
        )
        answer = _parse_json_response(answer_response.content)
        if not isinstance(answer.get("answer"), str) or not answer["answer"].strip():
            raise ValueError("選択pageから回答を取得できませんでした")
        return {
            "answer": answer["answer"].strip(),
            "reason": str(answer.get("reason", "")).strip(),
            "page_number": page_number,
            "page_count": len(pages),
            "candidate_page_numbers": candidate_page_numbers,
            "candidate_count": len(candidate_page_numbers),
            "candidate_index": "all image pages as low-detail images",
            "images_sent_to_api": len(pages) + len(candidate_pages) + 3,
        }


def _pdf_page_images(path: Path) -> list[tuple[int, Image.Image]]:
    reader = PdfReader(path)
    if len(reader.pages) > MAX_PDF_PAGES:
        # Check the page count before decoding images to limit memory use for large PDFs.
        raise ValueError(f"PDFが{MAX_PDF_PAGES} pageの上限を超えています")
    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        images = [item.image for item in page.images]
        if not images:
            continue
        image = max(images, key=lambda item: item.width * item.height)
        pages.append((page_number, image.convert("RGB")))
    return pages


__all__ = ["AnalysisImageAnalyzer", "PdfPageVisionAnalyzer"]
