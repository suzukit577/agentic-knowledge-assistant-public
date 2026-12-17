"""文書を形式に応じて読み込み、検索用の断片へ分割する"""

from langchain_community.document_loaders import (
    Docx2txtLoader,
    PyPDFLoader,
    TextLoader,
)
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag_app.document_loading_presentation import load_presentation_profiles
from rag_app.document_loading_tabular import (
    load_csv_profile,
    load_spreadsheet_profiles,
)
from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)

CHUNK_SIZE = 2048
CHUNK_OVERLAP = 256
CHUNKING_VERSION = "recursive-2048-256-v1"
LOADER_VERSION = "workspace-loaders-v3-tabular-presentation-profile"
_TEXT_EXTENSIONS = {".json", ".md", ".py", ".txt", ".yaml", ".yml"}
_SAFE_LOCATOR_FIELDS = {
    "page",
    "page_label",
    "page_number",
    "row",
    "sheet_name",
    "slide_number",
}


def load_document(record: DocumentRecord) -> list[Document]:
    """1 recordを読み、pathを除いた公開provenanceを付ける"""

    if DocumentCapability.SEMANTIC_SEARCH not in record.capabilities:
        return []
    extension = record.extension
    try:
        if extension in _TEXT_EXTENSIONS:
            documents = TextLoader(str(record.local_path), encoding="utf-8").load()
        elif extension == ".csv":
            documents = load_csv_profile(record)
        elif extension == ".pdf":
            documents = PyPDFLoader(str(record.local_path)).load()
        elif extension in {".xlsx", ".xlsm"}:
            documents = load_spreadsheet_profiles(record)
        elif extension == ".pptx":
            documents = load_presentation_profiles(record)
        elif extension == ".docx":
            documents = Docx2txtLoader(str(record.local_path)).load()
        else:
            return []
    # Third-party loaderは形式ごとに異なる例外を返すため、1文書の
    # parse失敗をworkspace全体の起動失敗にしない境界でまとめて扱う
    except Exception as error:  # noqa: BLE001
        # Parser由来のpathを外部logへ出さず、opaque IDと型だけで診断する
        print(
            "skip document: "
            f"document_id={record.document_id} error_type={type(error).__name__}"
        )
        return []

    base_metadata = _public_metadata(record)
    for document in documents:
        locators = {
            key: value
            for key, value in document.metadata.items()
            if key in _SAFE_LOCATOR_FIELDS and isinstance(value, (str, int))
        }
        # Loader固有metadataには絶対pathが含まれ得るためallowlistで作り直す
        document.metadata = {**base_metadata, **locators}
    return documents


def load_snapshot_documents(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """Snapshot内のsemantic-search対応文書だけを読み込む"""

    documents: list[Document] = []
    for record in snapshot.documents:
        documents.extend(load_document(record))
    return documents


def load_and_split_snapshot(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """Snapshot文書を再現可能な設定でchunkへ分割する"""

    documents = load_snapshot_documents(snapshot)
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    ).split_documents(documents)


def _public_metadata(record: DocumentRecord) -> dict[str, str | None]:
    return {
        "document_id": record.document_id,
        "snapshot_id": record.snapshot_id,
        "title": record.title,
        "collection": record.collection,
        "role": record.role,
        "extension": record.extension,
        "publisher": record.publisher,
        "source_url": record.source_url,
        "license_name": record.license_name,
        "license_url": record.license_url,
    }
