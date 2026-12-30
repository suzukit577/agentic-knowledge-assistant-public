"""Find notebooks and images in the fixed catalog and load notebook JSON."""

import json
from collections.abc import Callable

from PIL import Image

from rag_app.tools.discovery_result import complete_discovery_result
from rag_app.tools.notebook_helpers import _normalize
from rag_app.tools.notebook_models import ImageRecord, NotebookRecord
from rag_app.workspace_models import DocumentCapability, DocumentWorkspaceSnapshot
from rag_app.workspace_file_support import verify_document_version

MAX_ARTIFACTS = 50


class NotebookDiscoveryMixin:
    """Manage artifacts by snapshot document ID without executing code."""

    def __init__(
        self,
        snapshot: DocumentWorkspaceSnapshot,
        image_analyzer: Callable[[Image.Image, str, str], dict] | None = None,
    ) -> None:
        self.snapshot = snapshot
        self.image_analyzer = image_analyzer
        notebooks = sorted(
            (
                document
                for document in snapshot.documents
                if DocumentCapability.NOTEBOOK_INSPECTION in document.capabilities
            ),
            key=lambda document: _normalize(document.title),
        )
        images = sorted(
            (
                document
                for document in snapshot.documents
                if DocumentCapability.IMAGE_INSPECTION in document.capabilities
                and document.extension in {".png", ".jpg", ".jpeg"}
            ),
            key=lambda document: _normalize(document.title),
        )
        self.notebooks = [
            NotebookRecord(document.document_id, document.local_path, document.title)
            for document in notebooks
        ]
        self.images = [
            ImageRecord(document.document_id, document.local_path, document.title)
            for document in images
        ]
        self.notebooks_by_id = {record.notebook_id: record for record in self.notebooks}
        self.images_by_id = {record.image_id: record for record in self.images}

    def list_artifacts(
        self,
        name_contains: str,
        extensions: list[str],
        limit: int,
    ) -> dict:
        """Filter notebook and image candidates by title and format."""

        if not 1 <= limit <= MAX_ARTIFACTS:
            raise ValueError(f"limitは1から{MAX_ARTIFACTS}の範囲で指定してください")
        extension_set = {extension.lower() for extension in extensions}
        if extension_set - {".ipynb", ".png", ".jpg", ".jpeg"}:
            raise ValueError("未対応の拡張子が指定されています")
        query = _normalize(name_contains).casefold().strip()
        artifacts = [
            {
                "artifact_id": record.notebook_id,
                "document_id": record.notebook_id,
                "title": record.title,
                "extension": ".ipynb",
                "kind": "notebook",
            }
            for record in self.notebooks
            if (not query or query in _normalize(record.title).casefold())
            and (not extension_set or ".ipynb" in extension_set)
        ]
        artifacts.extend(
            {
                "artifact_id": record.image_id,
                "document_id": record.image_id,
                "title": record.title,
                "extension": record.path.suffix.lower(),
                "kind": "image",
            }
            for record in self.images
            if (not query or query in _normalize(record.title).casefold())
            and (not extension_set or record.path.suffix.lower() in extension_set)
        )
        artifacts.sort(key=lambda item: (_normalize(item["title"]), item["kind"]))
        return complete_discovery_result(
            {
                "ok": True,
                "matched_count": len(artifacts),
                "artifacts": artifacts[:limit],
                "truncated": len(artifacts) > limit,
            }
        )

    def _notebook(self, notebook_id: str) -> NotebookRecord:
        record = self.notebooks_by_id.get(notebook_id)
        if record is None:
            raise ValueError("未知のnotebook_idです")
        verify_document_version(self.snapshot.resolve(notebook_id))
        return record

    def _cells(self, record: NotebookRecord) -> list[dict]:
        try:
            notebook = json.loads(record.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError("Notebook JSONを読み込めませんでした") from error
        cells = notebook.get("cells")
        if not isinstance(cells, list):
            raise TypeError("Notebookにcells配列がありません")
        return cells
