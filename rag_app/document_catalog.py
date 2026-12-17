"""確定した文書一覧から、公開可能な項目だけを検索・ページ分割する"""

import unicodedata
from dataclasses import dataclass

from rag_app.workspace_models import DocumentWorkspaceSnapshot, PublicDocument

MAX_LIST_LIMIT = 100
MAX_FILTER_CHARS = 200


@dataclass(frozen=True)
class DocumentCatalogPage:
    """絞り込み後の総件数と、現在のpageに含める資料を保持する"""

    items: tuple[PublicDocument, ...]
    total: int
    limit: int
    offset: int


class DocumentCatalog:
    """Filesystemを再走査しないread-only資料一覧"""

    def __init__(self, snapshot: DocumentWorkspaceSnapshot) -> None:
        self.snapshot_id = snapshot.snapshot_id
        self.items = tuple(
            sorted(
                snapshot.public_documents,
                key=lambda item: (
                    _normalize(item.collection),
                    _normalize(item.role),
                    _normalize(item.title),
                    item.document_id,
                ),
            )
        )
        self.collections = tuple(
            sorted({item.collection for item in self.items}, key=_normalize)
        )

    def list_documents(
        self,
        *,
        query: str = "",
        collection: str = "",
        role: str = "",
        limit: int = 100,
        offset: int = 0,
    ) -> DocumentCatalogPage:
        """公開fieldだけでfilterし、上限付きpageを返す"""

        if not 1 <= limit <= MAX_LIST_LIMIT:
            raise ValueError(f"limitは1から{MAX_LIST_LIMIT}の範囲です")
        if offset < 0:
            raise ValueError("offsetは0以上です")
        if any(len(value) > MAX_FILTER_CHARS for value in (query, collection, role)):
            raise ValueError("検索条件が長すぎます")
        normalized_query = _normalize(query).strip()
        normalized_collection = _normalize(collection).strip()
        normalized_role = _normalize(role).strip()
        matches = tuple(
            item
            for item in self.items
            if _matches(item, normalized_query, normalized_collection, normalized_role)
        )
        return DocumentCatalogPage(
            items=matches[offset : offset + limit],
            total=len(matches),
            limit=limit,
            offset=offset,
        )


def create_document_catalog(snapshot: DocumentWorkspaceSnapshot) -> DocumentCatalog:
    """起動時snapshotからread-only catalogを作る"""

    return DocumentCatalog(snapshot)


def _matches(
    item: PublicDocument,
    query: str,
    collection: str,
    role: str,
) -> bool:
    searchable = _normalize(
        f"{item.title} {item.collection} {item.role} {item.extension}"
    )
    return (
        (not query or query in searchable)
        and (not collection or _normalize(item.collection) == collection)
        and (not role or _normalize(item.role) == role)
    )


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


__all__ = ["DocumentCatalog", "DocumentCatalogPage", "create_document_catalog"]
