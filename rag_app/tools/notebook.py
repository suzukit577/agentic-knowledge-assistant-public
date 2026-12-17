"""Notebookと保存済み画像を読み取り専用で調べる機能の公開窓口"""

from rag_app.tools.notebook_content import NotebookContentMixin
from rag_app.tools.notebook_discovery import NotebookDiscoveryMixin
from rag_app.tools.notebook_factory import create_notebook_tools
from rag_app.tools.notebook_image import NotebookImageMixin
from rag_app.tools.notebook_models import (
    AnalyzeImageInput,
    ImageRecord,
    InspectNotebookInput,
    ListArtifactsInput,
    NotebookRecord,
    SearchNotebookInput,
)


# 既存import pathを維持し、artifact管理・cell検索・画像解析を分離する
class NotebookToolkit(
    NotebookDiscoveryMixin,
    NotebookContentMixin,
    NotebookImageMixin,
):
    """Snapshot内の保存済み分析artifactだけを扱うtoolkit"""


__all__ = [
    "AnalyzeImageInput",
    "ImageRecord",
    "InspectNotebookInput",
    "ListArtifactsInput",
    "NotebookRecord",
    "NotebookToolkit",
    "SearchNotebookInput",
    "create_notebook_tools",
]
