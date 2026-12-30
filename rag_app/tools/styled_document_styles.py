"""Search DOCX and PPTX styles and pass PDF images to the vision pipeline."""

from pptx import Presentation

from rag_app.tools.styled_document_common import (
    W,
    _color_matches,
    _element_text,
    _state_matches,
    _validate_limit,
)
from rag_app.tools.styled_document_docx import (
    _docx_run_style,
    _flush_docx_span,
    _iter_docx_paragraphs,
    _matches_style,
)
from rag_app.tools.styled_document_pptx import (
    _iter_shape_runs,
    _iter_shapes,
    _run_font_rgb,
    _shape_fill_rgb,
)

MAX_SEARCH_FILES = 10


class StyledDocumentStyleMixin:
    """Restrict style matching to approved conditions without evaluating arbitrary code."""

    def extract_docx_styles(
        self,
        file_ids: list[str],
        highlight_color: str,
        font_color: str,
        bold: str,
        italic: str,
        underline: str,
        limit: int,
    ) -> dict:
        if not 1 <= len(file_ids) <= MAX_SEARCH_FILES:
            raise ValueError(
                f"file_idsは1件から{MAX_SEARCH_FILES}件の範囲で指定してください"
            )
        _validate_limit(limit)
        results = []
        # Combine adjacent matching runs into spans to avoid fragmented text answers.
        for file_id in file_ids:
            record = self._record(file_id, ".docx")
            paragraphs = list(_iter_docx_paragraphs(record.path))
            for locator, paragraph in paragraphs:
                paragraph_text = _element_text(paragraph)
                matching_runs = []
                for run_number, run in enumerate(
                    paragraph.findall(".//" + W + "r"),
                    start=1,
                ):
                    style = _docx_run_style(run)
                    if _matches_style(
                        style,
                        highlight_color,
                        font_color,
                        bold,
                        italic,
                        underline,
                    ):
                        matching_runs.append((run_number, _element_text(run), style))
                    else:
                        _flush_docx_span(
                            results,
                            record,
                            locator,
                            paragraph_text,
                            matching_runs,
                        )
                        matching_runs = []
                _flush_docx_span(
                    results,
                    record,
                    locator,
                    paragraph_text,
                    matching_runs,
                )
        if not results:
            raise ValueError("指定条件に一致するDOCX text runがありません")
        if len(results) > limit:
            raise ValueError("一致するDOCX text spanがlimitを超えています")
        return {
            "ok": True,
            "result_count": len(results),
            "results": results,
            "truncated": False,
        }

    def extract_pptx_styles(
        self,
        file_id: str,
        slide_numbers: list[int],
        font_color: str,
        fill_color: str,
        bold: str,
        italic: str,
        underline: str,
        limit: int,
    ) -> dict:
        _validate_limit(limit)
        record = self._record(file_id, ".pptx")
        presentation = Presentation(record.path)
        requested = set(slide_numbers)
        if requested and (
            min(requested) < 1 or max(requested) > len(presentation.slides)
        ):
            raise ValueError("slide_numbersが範囲外です")
        results = []
        for slide_number, slide in enumerate(presentation.slides, start=1):
            if requested and slide_number not in requested:
                continue
            for shape in _iter_shapes(slide.shapes):
                shape_fill = _shape_fill_rgb(shape)
                for paragraph_number, run_number, run in _iter_shape_runs(shape):
                    style = {
                        "font_color": _run_font_rgb(run),
                        "fill_color": shape_fill,
                        "bold": run.font.bold,
                        "italic": run.font.italic,
                        "underline": run.font.underline,
                    }
                    if not (
                        _color_matches(style["font_color"], font_color)
                        and _color_matches(style["fill_color"], fill_color)
                        and _state_matches(style["bold"], bold)
                        and _state_matches(style["italic"], italic)
                        and _state_matches(style["underline"], underline)
                    ):
                        continue
                    if not run.text:
                        continue
                    results.append(
                        {
                            "file_id": record.file_id,
                            "document_id": record.file_id,
                            "title": record.title,
                            "text": run.text,
                            "slide_number": slide_number,
                            "shape_id": shape.shape_id,
                            "shape_name": shape.name,
                            "paragraph_number": paragraph_number,
                            "run_number": run_number,
                            "position": {
                                "left": shape.left,
                                "top": shape.top,
                                "width": shape.width,
                                "height": shape.height,
                            },
                            "style": style,
                        }
                    )
        if not results:
            raise ValueError("指定条件に一致するPPTX text runがありません")
        if len(results) > limit:
            raise ValueError("一致するPPTX text runがlimitを超えています")
        return {
            "ok": True,
            "result_count": len(results),
            "results": results,
            "truncated": False,
        }

    def analyze_pdf(self, file_id: str) -> dict:
        record = self._record(file_id, ".pdf")
        if self.pdf_analyzer is None:
            raise ValueError("PDF page画像の解析機能がありません")
        result = self.pdf_analyzer(record.path)
        if not isinstance(result, dict) or not result.get("answer"):
            raise ValueError("PDF page画像から根拠を取得できませんでした")
        return {
            "ok": True,
            "file_id": record.file_id,
            "document_id": record.file_id,
            "title": record.title,
            **result,
        }
