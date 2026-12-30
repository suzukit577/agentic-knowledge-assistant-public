"""Index formatted documents from the fixed catalog by document ID."""

from collections.abc import Callable
from pathlib import Path

from rag_app.tools.discovery_result import complete_discovery_result
from rag_app.tools.styled_document_common import _normalize
from rag_app.tools.styled_document_models import StyledDocumentRecord
from rag_app.workspace_models import DocumentCapability, DocumentWorkspaceSnapshot
from rag_app.workspace_file_support import verify_document_version

SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".pptx"}
MAX_FILES = 30


class StyledDocumentDiscoveryMixin:
    """List only snapshot records without rescanning the filesystem."""

    def __init__(
        self,
        snapshot: DocumentWorkspaceSnapshot,
        pdf_analyzer: Callable[[Path], dict] | None = None,
    ) -> None:
        self.snapshot = snapshot
        self.pdf_analyzer = pdf_analyzer
        documents = sorted(
            (
                document
                for document in snapshot.documents
                if document.extension in SUPPORTED_EXTENSIONS
                and DocumentCapability.STYLE_INSPECTION in document.capabilities
            ),
            key=lambda document: _normalize(document.title),
        )
        self.records = [
            StyledDocumentRecord(
                file_id=document.document_id,
                path=document.local_path,
                title=document.title,
                collection=document.collection,
                role=document.role,
            )
            for document in documents
        ]
        self.records_by_id = {record.file_id: record for record in self.records}

    def list_documents(
        self,
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """Filter candidates for style analysis by public metadata."""

        if not 1 <= limit <= MAX_FILES:
            raise ValueError(f"limitは1から{MAX_FILES}の範囲で指定してください")
        extension_set = {extension.lower() for extension in extensions}
        if extension_set - SUPPORTED_EXTENSIONS:
            raise ValueError("未対応の拡張子が指定されています")
        query = _normalize(name_contains).casefold().strip()
        normalized_collection = _normalize(collection).casefold().strip()
        normalized_role = _normalize(role).casefold().strip()
        matches = [
            record
            for record in self.records
            if (not query or query in _normalize(record.title).casefold())
            and (not extension_set or record.path.suffix.lower() in extension_set)
            and (
                not normalized_collection
                or _normalize(record.collection).casefold() == normalized_collection
            )
            and (
                not normalized_role
                or _normalize(record.role).casefold() == normalized_role
            )
        ]
        return complete_discovery_result(
            {
                "ok": True,
                "matched_count": len(matches),
                "documents": [
                    {
                        "document_id": record.file_id,
                        "title": record.title,
                        "extension": record.path.suffix.lower(),
                        "collection": record.collection,
                        "role": record.role,
                    }
                    for record in matches[:limit]
                ],
                "truncated": len(matches) > limit,
            }
        )

    def _record(
        self,
        file_id: str,
        expected_extension: str | None = None,
    ) -> StyledDocumentRecord:
        record = self.records_by_id.get(file_id)
        if record is None:
            raise ValueError("未知のdocument_idです")
        if expected_extension and record.path.suffix.lower() != expected_extension:
            raise ValueError(f"{expected_extension}のdocument_idを指定してください")
        verify_document_version(self.snapshot.resolve(file_id))
        return record
