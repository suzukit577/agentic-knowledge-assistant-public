"""Discover documents across the snapshot and narrow follow-up searches by ID."""

import unicodedata

from rag_app.tools.discovery_result import complete_discovery_result
from rag_app.tools.retrieval_helpers import PLAIN_TEXT_EXTENSIONS
from rag_app.tools.retrieval_projection import project_result_chunks
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)
from rag_app.workspace_file_support import verify_document_version

MAX_SECTION_LINES = 200
MAX_SECTION_CHARS = 12_000


class RetrievalToolkit:
    """Restrict read-only search to the startup snapshot."""

    def __init__(self, snapshot: DocumentWorkspaceSnapshot, vector_store) -> None:
        self.snapshot = snapshot
        self.vector_store = vector_store
        self.records = tuple(
            record
            for record in snapshot.documents
            if DocumentCapability.SEMANTIC_SEARCH in record.capabilities
        )
        # Allow follow-up inspection only for IDs already returned to the agent to prevent guessing.
        # Each request gets its own toolkit and private state.
        self._available_document_ids: set[str] = set()

    def list_documents(
        self,
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """Filter by public metadata and return opaque IDs."""

        normalized_extensions = {
            value.lower() if value.startswith(".") else f".{value.lower()}"
            for value in extensions
        }
        known_extensions = {record.extension for record in self.records}
        if normalized_extensions - known_extensions:
            raise ValueError("workspaceにない拡張子が指定されました")
        query = _normalize(name_contains).casefold().strip()
        normalized_collection = _normalize(collection).casefold().strip()
        normalized_role = _normalize(role).casefold().strip()
        matches = [
            record
            for record in self.records
            if (not query or query in _normalize(record.title).casefold())
            and (not normalized_extensions or record.extension in normalized_extensions)
            and (
                not normalized_collection
                or _normalize(record.collection).casefold() == normalized_collection
            )
            and (
                not normalized_role
                or _normalize(record.role).casefold() == normalized_role
            )
        ]
        visible = matches[:limit]
        self._available_document_ids.update(item.document_id for item in visible)
        return complete_discovery_result(
            {
                "ok": True,
                "matched_count": len(matches),
                "documents": [_public_record(record) for record in visible],
                "truncated": len(matches) > limit,
            }
        )

    def search_documents(
        self,
        query: str,
        document_ids: list[str],
        limit: int,
    ) -> dict:
        """Search only chunks belonging to the specified IDs."""

        self._require_selection()
        if len(set(document_ids)) != len(document_ids):
            raise ValueError("document_idsに重複があります")
        records = [self._selected_record(document_id) for document_id in document_ids]
        search_filter: dict = (
            {"document_id": records[0].document_id}
            if len(records) == 1
            else {"document_id": {"$in": [item.document_id for item in records]}}
        )
        results = self.vector_store.similarity_search_with_score(
            query.strip(),
            k=limit,
            filter=search_filter,
        )
        records_by_id = {record.document_id: record for record in records}
        chunks = project_result_chunks(results, records_by_id)
        if not chunks:
            raise ValueError("指定した文書から検索結果を取得できませんでした")
        return {
            "ok": True,
            "searched_document_count": len(records),
            "result_count": len(chunks),
            "chunks": chunks,
            "limit_reached": len(results) == limit,
        }

    def discover_documents(self, query: str, limit: int) -> dict:
        """Search all semantic documents in the snapshot without requiring document names."""

        # Use a separate tool for unrestricted discovery to preserve ID checks on follow-up searches.
        results = self.vector_store.similarity_search_with_score(
            query.strip(),
            k=limit,
        )
        records_by_id = {record.document_id: record for record in self.records}
        chunks = project_result_chunks(results, records_by_id)
        if not chunks:
            raise ValueError("workspace全体から検索結果を取得できませんでした")
        # Allow subsequent calls to reference only IDs returned in search results.
        self._available_document_ids.update(
            chunk["document_id"]
            for chunk in chunks
            if isinstance(chunk.get("document_id"), str)
        )
        return {
            "ok": True,
            "searched_document_count": len(self.records),
            "result_count": len(chunks),
            "chunks": chunks,
            "limit_reached": len(results) == limit,
        }

    def read_document_section(
        self,
        document_id: str,
        start_line: int,
        end_line: int,
    ) -> dict:
        """Return a bounded range of lines from a plain-text source."""

        self._require_selection()
        record = self._selected_record(document_id)
        if record.extension not in PLAIN_TEXT_EXTENSIONS:
            raise ValueError("行範囲の取得はplain text形式だけに対応しています")
        if end_line < start_line or end_line - start_line + 1 > MAX_SECTION_LINES:
            raise ValueError("行範囲が不正です")
        lines = record.local_path.read_text(encoding="utf-8").splitlines()
        if start_line > len(lines):
            raise ValueError("start_lineが文書の行数を超えています")
        actual_end = min(end_line, len(lines))
        content = "\n".join(lines[start_line - 1 : actual_end])
        return {
            "ok": True,
            "document_id": record.document_id,
            "title": record.title,
            "start_line": start_line,
            "end_line": actual_end,
            "total_lines": len(lines),
            "content": content[:MAX_SECTION_CHARS],
            "content_truncated": len(content) > MAX_SECTION_CHARS,
            "has_more_before": start_line > 1,
            "has_more_after": actual_end < len(lines),
        }

    def _semantic_record(self, document_id: str) -> DocumentRecord:
        try:
            record = self.snapshot.resolve(document_id)
        except KeyError as error:
            raise ValueError("未知のdocument_idです") from error
        if DocumentCapability.SEMANTIC_SEARCH not in record.capabilities:
            raise ValueError("指定文書はsemantic searchに対応していません")
        return record

    def _selected_record(self, document_id: str) -> DocumentRecord:
        """Resolve only IDs exposed earlier in this request to their source records."""

        if document_id not in self._available_document_ids:
            raise ValueError("tool結果にないdocument_idは指定できません")
        record = self._semantic_record(document_id)
        verify_document_version(record)
        return record

    def _require_selection(self) -> None:
        """Prevent follow-up inspection based on guessed document IDs."""

        if not self._available_document_ids:
            raise ValueError(
                "最初にworkspace全体から関連資料を発見または列挙してください"
            )


def _public_record(record: DocumentRecord) -> dict:
    return {
        "document_id": record.document_id,
        "title": record.title,
        "extension": record.extension,
        "collection": record.collection,
        "role": record.role,
    }


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value)
