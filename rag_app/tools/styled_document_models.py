"""Define formatted document tool inputs and internal document data."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

ColorFilter = Literal[
    "any",
    "present",
    "none",
    "black",
    "white",
    "red",
    "yellow",
    "green",
    "blue",
    "magenta",
    "cyan",
    "gray",
]
StyleFilter = Literal["any", "true", "false"]

# Keep schemas independent of implementation splits to preserve the agent contract.


class ListDocumentsInput(BaseModel):
    """Filter workspace documents eligible for style analysis."""

    name_contains: str = Field(
        description="ファイル名に含まれる文字。指定しない場合は空文字"
    )
    extensions: list[Literal[".docx", ".pdf", ".pptx"]] = Field(
        description="対象拡張子。指定しない場合は空配列"
    )
    collection: str = Field(description="collection。指定しない場合は空文字")
    role: str = Field(description="role。指定しない場合は空文字")
    limit: int = Field(description="返すファイル数。1から30")


class InspectDocumentInput(BaseModel):
    """Inspect document structure by issued file ID."""

    file_id: str = Field(description="list_styled_documentsが返したfile_id")


class SearchDocumentInput(BaseModel):
    """Find snippets with locators in previously listed documents."""

    query: str = Field(description="2から4個の固有語を空白で区切った検索語")
    file_ids: list[str] = Field(description="list_styled_documentsが返したfile_id")
    limit: int = Field(description="返す位置付きsnippet数。1から50")


class DocxStyleInput(BaseModel):
    """Search DOCX run styles with approved criteria."""

    file_ids: list[str] = Field(description="候補DOCXのfile_id。1から10件")
    highlight_color: ColorFilter = Field(description="runのhighlight色")
    font_color: ColorFilter = Field(description="runの文字色")
    bold: StyleFilter = Field(description="太字条件")
    italic: StyleFilter = Field(description="italic条件")
    underline: StyleFilter = Field(description="下線条件")
    limit: int = Field(description="返す連続text span数。1から50")


class PptxStyleInput(BaseModel):
    """Search PPTX text run styles with approved criteria."""

    file_id: str = Field(description="対象PPTXのfile_id")
    slide_numbers: list[int] = Field(description="対象slide番号。全slideの場合は空配列")
    font_color: ColorFilter = Field(description="runの文字色")
    fill_color: ColorFilter = Field(description="text shapeの背景色")
    bold: StyleFilter = Field(description="太字条件")
    italic: StyleFilter = Field(description="italic条件")
    underline: StyleFilter = Field(description="下線条件")
    limit: int = Field(description="返す連続text span数。1から50")


class AnalyzePdfInput(BaseModel):
    """Limit vision analysis to previously identified PDFs."""

    file_id: str = Field(description="対象PDFのfile_id")


@dataclass(frozen=True)
class StyledDocumentRecord:
    """Map file IDs for style analysis to paths inside the application only."""

    file_id: str
    path: Path
    title: str
    collection: str
    role: str
