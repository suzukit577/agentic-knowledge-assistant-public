"""表形式資料を内容から探し、既存の決定的toolへdocument IDを渡す"""

from pydantic import BaseModel, Field

from rag_app.tools.retrieval_projection import project_result_chunks
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentWorkspaceSnapshot,
)


class DiscoverTabularInput(BaseModel):
    """ファイル名なしで表資料を検索するbounded input"""

    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(ge=1, le=5)


def discover_tabular_documents(
    snapshot: DocumentWorkspaceSnapshot,
    vector_store,
    *,
    query: str,
    extensions: set[str],
    limit: int,
) -> dict:
    """Active snapshot内の指定表形式だけをsemantic searchする"""

    records = tuple(
        document
        for document in snapshot.documents
        if document.extension in extensions
        and DocumentCapability.TABLE_ANALYSIS in document.capabilities
        and DocumentCapability.SEMANTIC_SEARCH in document.capabilities
    )
    if not records:
        raise ValueError("検索できる表形式資料がありません")
    document_ids = [record.document_id for record in records]
    search_filter: dict = (
        {"document_id": document_ids[0]}
        if len(document_ids) == 1
        else {"document_id": {"$in": document_ids}}
    )
    results = vector_store.similarity_search_with_score(
        query.strip(),
        k=limit,
        filter=search_filter,
    )
    records_by_id = {record.document_id: record for record in records}
    chunks = project_result_chunks(results, records_by_id)
    if not chunks:
        raise ValueError("表形式資料から有効な検索結果を取得できませんでした")
    return {
        "ok": True,
        "searched_document_count": len(records),
        "result_count": len(chunks),
        "chunks": chunks,
        "limit_reached": len(results) == limit,
    }


__all__ = ["DiscoverTabularInput", "discover_tabular_documents"]
