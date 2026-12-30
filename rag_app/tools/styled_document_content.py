"""Inspect document structure and find text with source locations."""

from collections import Counter

from pptx import Presentation
from pypdf import PdfReader

from rag_app.tools.styled_document_common import (
    W,
    _element_text,
    _normalize,
    _query_terms,
)
from rag_app.tools.styled_document_docx import _docx_run_style, _iter_docx_paragraphs
from rag_app.tools.styled_document_models import StyledDocumentRecord
from rag_app.tools.styled_document_pptx import (
    _iter_shape_paragraphs,
    _iter_shape_runs,
    _iter_shapes,
    _run_font_rgb,
    _shape_fill_rgb,
)

MAX_SEARCH_FILES = 10
MAX_RESULTS = 50
MAX_SNIPPET_CHARS = 1_000


class StyledDocumentContentMixin:
    """Open source documents in read-only mode and preserve text locations."""

    def inspect_document(self, file_id: str) -> dict:
        record = self._record(file_id)
        extension = record.path.suffix.lower()
        if extension == ".docx":
            paragraphs = list(_iter_docx_paragraphs(record.path))
            highlight_counts = Counter()
            font_color_counts = Counter()
            for _, paragraph in paragraphs:
                for run in paragraph.findall(".//" + W + "r"):
                    style = _docx_run_style(run)
                    if style["highlight_color"]:
                        highlight_counts[style["highlight_color"]] += 1
                    if style["font_color"]:
                        font_color_counts[style["font_color"]] += 1
            details = {
                "paragraph_count": len(paragraphs),
                "table_count": len(
                    {
                        locator.split("/", 1)[0]
                        for locator, _ in paragraphs
                        if locator.startswith("table_")
                    }
                ),
                "highlight_run_counts": dict(highlight_counts),
                "font_color_run_counts": dict(font_color_counts),
            }
        elif extension == ".pptx":
            presentation = Presentation(record.path)
            slides = []
            for number, slide in enumerate(presentation.slides, start=1):
                fills = Counter()
                fonts = Counter()
                for shape in _iter_shapes(slide.shapes):
                    fill_color = _shape_fill_rgb(shape)
                    if fill_color:
                        fills[fill_color] += 1
                    for _, _, run in _iter_shape_runs(shape):
                        font_color = _run_font_rgb(run)
                        if font_color:
                            fonts[font_color] += 1
                title = (
                    slide.shapes.title.text.strip()
                    if slide.shapes.title is not None
                    else ""
                )
                slides.append(
                    {
                        "slide_number": number,
                        "title": title,
                        "shape_fill_colors": dict(fills),
                        "font_colors": dict(fonts),
                    }
                )
            details = {"slide_count": len(slides), "slides": slides}
        else:
            reader = PdfReader(record.path)
            pages = []
            for number, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                image_count = len(list(page.images))
                pages.append(
                    {
                        "page_number": number,
                        "extractable_text_length": len(text),
                        "has_extractable_text": bool(text),
                        "image_count": image_count,
                        "has_images": image_count > 0,
                        "text_preview": text[:300],
                    }
                )
            details = {
                "page_count": len(pages),
                "extractable_text_page_count": sum(
                    page["has_extractable_text"] for page in pages
                ),
                "image_page_count": sum(page["has_images"] for page in pages),
                "raster_only": all(
                    not page["has_extractable_text"] and page["image_count"]
                    for page in pages
                ),
                "pages": pages,
            }
        return {
            "ok": True,
            "file_id": record.file_id,
            "document_id": record.file_id,
            "title": record.title,
            "extension": extension,
            **details,
        }

    def search_text(
        self,
        query: str,
        file_ids: list[str],
        limit: int,
    ) -> dict:
        if not query.strip():
            raise ValueError("queryを空にはできません")
        if not 1 <= len(file_ids) <= MAX_SEARCH_FILES:
            raise ValueError(
                f"file_idsは1件から{MAX_SEARCH_FILES}件の範囲で指定してください"
            )
        if not 1 <= limit <= MAX_RESULTS:
            raise ValueError(f"limitは1から{MAX_RESULTS}の範囲で指定してください")
        records = [self._record(file_id) for file_id in file_ids]
        terms = _query_terms(query)
        results = []
        for record in records:
            for locator, text in self._text_segments(record):
                normalized = _normalize(text).casefold()
                matched = [term for term in terms if term in normalized]
                if not matched:
                    continue
                results.append(
                    {
                        "file_id": record.file_id,
                        "document_id": record.file_id,
                        "title": record.title,
                        "locator": locator,
                        "content": text[:MAX_SNIPPET_CHARS],
                        "matched_terms": matched,
                        "_score": len(matched),
                    }
                )
        results.sort(key=lambda item: (-item["_score"], item["title"], item["locator"]))
        if not results:
            raise ValueError("指定文書から検索語に一致する本文を取得できませんでした")
        visible = []
        for item in results[:limit]:
            item = dict(item)
            item.pop("_score")
            visible.append(item)
        return {
            "ok": True,
            "searched_file_count": len(records),
            "result_count": len(visible),
            "results": visible,
            "truncated": len(results) > limit,
        }

    def text_segments(self, file_id: str) -> list[tuple[str, str]]:
        """Return located text for read-only operations such as R07. This internal API reuses format-specific extraction without exposing another agent tool, modifying Office files or executing code."""

        return self._text_segments(self._record(file_id))

    def _text_segments(
        self,
        record: StyledDocumentRecord,
    ) -> list[tuple[str, str]]:
        extension = record.path.suffix.lower()
        if extension == ".docx":
            return [
                (locator, _element_text(paragraph))
                for locator, paragraph in _iter_docx_paragraphs(record.path)
                if _element_text(paragraph).strip()
            ]
        if extension == ".pptx":
            presentation = Presentation(record.path)
            return [
                (
                    (
                        f"slide_{slide_number:03d}/shape_{shape.shape_id}/"
                        f"paragraph_{paragraph_number:03d}"
                    ),
                    "".join(run.text for run in paragraph.runs),
                )
                for slide_number, slide in enumerate(presentation.slides, start=1)
                for shape in _iter_shapes(slide.shapes)
                for paragraph_number, paragraph in _iter_shape_paragraphs(shape)
                if "".join(run.text for run in paragraph.runs).strip()
            ]
        return [
            (f"page_{page_number:03d}", text)
            for page_number, page in enumerate(
                PdfReader(record.path).pages,
                start=1,
            )
            if (text := (page.extract_text() or "").strip())
        ]
