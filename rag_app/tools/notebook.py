"""Expose read-only inspection of notebooks and saved images."""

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


# Keep import paths stable while separating artifact handling, cell search and image analysis.
class NotebookToolkit(
    NotebookDiscoveryMixin,
    NotebookContentMixin,
    NotebookImageMixin,
):
    """Work only with saved analysis artifacts from the snapshot."""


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
