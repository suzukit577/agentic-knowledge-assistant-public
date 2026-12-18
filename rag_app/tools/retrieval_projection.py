"""検索indexの結果を、pathを含まないAgent向けchunkへ変換する"""

from rag_app.tools.retrieval_helpers import find_line_range
from rag_app.workspace_file_support import verify_document_version
from rag_app.workspace_models import DocumentRecord

_LOCATOR_FIELDS = ("page", "page_number", "row", "sheet_name", "slide_number")


def project_result_chunks(
    results,
    records_by_id: dict[str, DocumentRecord],
) -> list[dict]:
    """Active snapshotで解決できる結果だけを公開可能な形へ射影する"""

    chunks = []
    verified_ids: set[str] = set()
    for document, score in results:
        document_id = document.metadata.get("document_id")
        if not isinstance(document_id, str):
            continue
        record = records_by_id.get(document_id)
        # 古いindexや破損metadataを現在の資料として扱わない
        if record is None:
            continue
        if record.document_id not in verified_ids:
            verify_document_version(record)
            verified_ids.add(record.document_id)
        chunk = {
            "document_id": record.document_id,
            "title": record.title,
            "content": document.page_content,
            "distance": round(float(score), 6),
        }
        line_range = find_line_range(record.local_path, document.page_content)
        if line_range:
            chunk["start_line"], chunk["end_line"] = line_range
        for key in _LOCATOR_FIELDS:
            if key in document.metadata:
                chunk[key] = document.metadata[key]
        chunks.append(chunk)
    return chunks
