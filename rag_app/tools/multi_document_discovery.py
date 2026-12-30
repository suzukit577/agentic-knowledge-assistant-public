"""Map comparison candidates in the fixed catalog to document IDs."""

from rag_app.tools.discovery_result import complete_discovery_result
from rag_app.tools.multi_document_helpers import _normalize
from rag_app.tools.multi_document_models import MultiDocumentRecord, NumericFact
from rag_app.tools.styled_document import StyledDocumentToolkit
from rag_app.workspace_models import DocumentCapability, DocumentWorkspaceSnapshot
from rag_app.workspace_file_support import verify_document_version

SUPPORTED_EXTENSIONS = {
    ".docx",
    ".json",
    ".md",
    ".pdf",
    ".pptx",
    ".py",
    ".txt",
    ".yaml",
    ".yml",
}
MAX_FILES = 100


class MultiDocumentDiscoveryMixin:
    """List only snapshot entries without rescanning the filesystem."""

    def __init__(self, snapshot: DocumentWorkspaceSnapshot) -> None:
        self.snapshot = snapshot
        self.styled_toolkit = StyledDocumentToolkit(snapshot)
        self.records = tuple(
            MultiDocumentRecord(
                document_id=document.document_id,
                path=document.local_path,
                title=document.title,
                collection=document.collection,
                role=document.role,
                extension=document.extension,
            )
            for document in sorted(
                (
                    document
                    for document in snapshot.documents
                    if DocumentCapability.MULTI_DOCUMENT_COMPARISON
                    in document.capabilities
                    and document.extension in SUPPORTED_EXTENSIONS
                ),
                key=lambda document: (
                    _normalize(document.title).casefold(),
                    document.document_id,
                ),
            )
        )
        self.records_by_id = {record.document_id: record for record in self.records}
        self.facts: dict[str, NumericFact] = {}

    def list_documents(
        self,
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """Filter documents by title, format and public classification."""

        if not 1 <= limit <= MAX_FILES:
            raise ValueError(f"limitは1から{MAX_FILES}の範囲で指定してください")
        extension_set = {
            value.lower() if value.startswith(".") else f".{value.lower()}"
            for value in extensions
        }
        if extension_set - SUPPORTED_EXTENSIONS:
            raise ValueError("未対応の拡張子が指定されています")
        query = _normalize(name_contains).casefold().strip()
        selected_collection = _normalize(collection).casefold().strip()
        selected_role = _normalize(role).casefold().strip()
        matches = [
            record
            for record in self.records
            if (not query or query in _normalize(record.title).casefold())
            and (not extension_set or record.extension in extension_set)
            and (
                not selected_collection
                or _normalize(record.collection).casefold() == selected_collection
            )
            and (
                not selected_role or _normalize(record.role).casefold() == selected_role
            )
        ]
        return complete_discovery_result(
            {
                "ok": True,
                "matched_count": len(matches),
                "documents": [
                    self._visible_record(record) for record in matches[:limit]
                ],
                "truncated": len(matches) > limit,
            }
        )

    @staticmethod
    def _visible_record(record: MultiDocumentRecord) -> dict:
        return {
            "document_id": record.document_id,
            "title": record.title,
            "extension": record.extension,
            "collection": record.collection,
            "role": record.role,
        }

    def _records(self, document_ids: list[str]) -> list[MultiDocumentRecord]:
        if len(set(document_ids)) != len(document_ids):
            raise ValueError("document IDに重複があります")
        return [self._record(document_id) for document_id in document_ids]

    def _record(self, document_id: str) -> MultiDocumentRecord:
        record = self.records_by_id.get(document_id)
        if record is None:
            raise ValueError("未知のdocument IDです")
        verify_document_version(self.snapshot.resolve(document_id))
        return record

    def _fact(self, fact_id: str) -> NumericFact:
        fact = self.facts.get(fact_id)
        if fact is None:
            raise ValueError("未知のfact IDです")
        return fact
