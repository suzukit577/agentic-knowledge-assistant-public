"""Notebookツールの入力形式と、内部で使うファイル情報を定義する"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

# pathではなくopaque IDだけをAgent入力に許可する


class ListArtifactsInput(BaseModel):
    """NotebookとPNGの候補を絞り込む入力"""

    name_contains: str = Field(
        description="ファイル名に含まれる文字。指定しない場合は空文字"
    )
    extensions: list[Literal[".ipynb", ".png"]] = Field(
        description="対象拡張子。指定しない場合は空配列"
    )
    limit: int = Field(description="返すartifact数。1から50")


class InspectNotebookInput(BaseModel):
    """発行済みNotebook IDで保存済み構造を確認する入力"""

    notebook_id: str = Field(description="list_analysis_artifactsが返したnotebook ID")


class SearchNotebookInput(BaseModel):
    """Notebookのsourceと保存済みtext outputを検索する入力"""

    notebook_id: str = Field(description="list_analysis_artifactsが返したnotebook ID")
    query: str = Field(
        description="cell source・保存済みtext outputを探す2から4個の検索語"
    )
    limit: int = Field(description="返すcell数。1から5")


class AnalyzeImageInput(BaseModel):
    """発行済み画像IDと限定したNotebook文脈をVisionへ渡す入力"""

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
    """Notebook IDと実pathをアプリ内部だけで対応付けるrecord"""

    notebook_id: str
    path: Path
    title: str


@dataclass(frozen=True)
class ImageRecord:
    """画像IDと実pathをアプリ内部だけで対応付けるrecord"""

    image_id: str
    path: Path
    title: str
