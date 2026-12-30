"""Define notebook tool inputs and internal file records."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

# Accept opaque IDs in agent input and exclude paths.


class ListArtifactsInput(BaseModel):
    """Filter notebook and PNG candidates."""

    name_contains: str = Field(
        description="ファイル名に含まれる文字。指定しない場合は空文字"
    )
    extensions: list[Literal[".ipynb", ".png"]] = Field(
        description="対象拡張子。指定しない場合は空配列"
    )
    limit: int = Field(description="返すartifact数。1から50")


class InspectNotebookInput(BaseModel):
    """Inspect saved notebook structure using an issued ID."""

    notebook_id: str = Field(description="list_analysis_artifactsが返したnotebook ID")


class SearchNotebookInput(BaseModel):
    """Search notebook source and saved text output."""

    notebook_id: str = Field(description="list_analysis_artifactsが返したnotebook ID")
    query: str = Field(
        description="cell source・保存済みtext outputを探す2から4個の検索語"
    )
    limit: int = Field(description="返すcell数。1から5")


class AnalyzeImageInput(BaseModel):
    """Provide an issued image ID and limited notebook context for vision analysis."""

    image_id: str = Field(
        description="list_analysis_artifactsまたはsearch_notebook_cellsが返したimage ID"
    )
    context_notebook_id: str = Field(
        description="画像と一緒に読むNotebook ID。不要なら空文字"
    )
    context_cell_numbers: list[int] = Field(
        description="画像と一緒に読む0始まりcell番号。不要なら空配列"
    )


@dataclass(frozen=True)
class NotebookRecord:
    """Map a notebook ID to a path only inside the application."""

    notebook_id: str
    path: Path
    title: str


@dataclass(frozen=True)
class ImageRecord:
    """Map an image ID to a path only inside the application."""

    image_id: str
    path: Path
    title: str
