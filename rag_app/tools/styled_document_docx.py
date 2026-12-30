"""Read text locations and character formatting from DOCX XML."""

from pathlib import Path
from zipfile import ZipFile

from defusedxml import ElementTree

from rag_app.tools.styled_document_common import W, _color_matches, _state_matches
from rag_app.tools.styled_document_models import StyledDocumentRecord

MAX_SNIPPET_CHARS = 1_000

# Keep XML locators for table positions lost by the high-level python-docx API.


def _iter_docx_paragraphs(path: Path):
    with ZipFile(path) as archive:
        # Disable resolution of embedded DTDs and external entities in DOCX files.
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    body = root.find(W + "body")
    if body is None:
        return
    paragraph_number = 0
    table_number = 0
    for child in body:
        if child.tag == W + "p":
            paragraph_number += 1
            yield f"paragraph_{paragraph_number:03d}", child
        elif child.tag == W + "tbl":
            table_number += 1
            for row_number, row in enumerate(child.findall(W + "tr"), start=1):
                for cell_number, cell in enumerate(row.findall(W + "tc"), start=1):
                    for cell_paragraph, paragraph in enumerate(
                        cell.findall(W + "p"),
                        start=1,
                    ):
                        yield (
                            (
                                f"table_{table_number:03d}/row_{row_number:03d}/"
                                f"cell_{cell_number:03d}/paragraph_{cell_paragraph:03d}"
                            ),
                            paragraph,
                        )


def _docx_run_style(run) -> dict:
    properties = run.find(W + "rPr")
    if properties is None:
        return {
            "highlight_color": None,
            "font_color": None,
            "bold": None,
            "italic": None,
            "underline": None,
        }
    highlight = properties.find(W + "highlight")
    color = properties.find(W + "color")
    return {
        "highlight_color": (
            highlight.get(W + "val") if highlight is not None else None
        ),
        "font_color": color.get(W + "val") if color is not None else None,
        "bold": _docx_on_off(properties.find(W + "b")),
        "italic": _docx_on_off(properties.find(W + "i")),
        "underline": _docx_on_off(properties.find(W + "u")),
    }


def _docx_on_off(element):
    if element is None:
        return None
    return element.get(W + "val", "true").casefold() not in {
        "0",
        "false",
        "none",
        "off",
    }


def _matches_style(
    style: dict,
    highlight_color: str,
    font_color: str,
    bold: str,
    italic: str,
    underline: str,
) -> bool:
    return (
        _color_matches(style["highlight_color"], highlight_color)
        and _color_matches(style["font_color"], font_color)
        and _state_matches(style["bold"], bold)
        and _state_matches(style["italic"], italic)
        and _state_matches(style["underline"], underline)
    )


def _flush_docx_span(
    results: list[dict],
    record: StyledDocumentRecord,
    locator: str,
    paragraph_text: str,
    runs: list[tuple[int, str, dict]],
) -> None:
    if not runs:
        return
    text = "".join(run[1] for run in runs)
    if not text:
        return
    results.append(
        {
            "file_id": record.file_id,
            "document_id": record.file_id,
            "title": record.title,
            "text": text,
            "locator": locator,
            "run_start": runs[0][0],
            "run_end": runs[-1][0],
            "paragraph_text": paragraph_text[:MAX_SNIPPET_CHARS],
            "style": runs[0][2],
        }
    )
