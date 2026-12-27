"""文書を形式に応じて読み込み、検索用の断片へ分割する"""

import re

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
CHUNKING_VERSION = "sections-2048-256-v2"
RECURSIVE_VERSION = "recursive-2048-256-v1"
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


def split_recursive_baseline(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """比較用に 418e966 の分割条件を再現し、現行の順位付けに渡す"""
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    ).split_documents(load_snapshot_documents(snapshot))


def load_and_split_snapshot(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """ページ・シート・スライドの境界を越えずに本文を分割する"""

    return [
        chunk
        for doc in load_snapshot_documents(snapshot)
        for chunk in split_document(doc)
    ]


def _sections(text: str, extension: str | None):
    """Wordの目次と本文を分け、本文中で再出する章名を区切りに使う"""

    if extension == ".docx":
        headings = set()
        pending = []
        in_outline = False
        for line in text.splitlines(keepends=True):
            label = line.strip()
            if label:
                name, tab, page = label.rpartition("\t")
                entry = bool(tab and name and page.isdecimal())
                if entry:
                    headings.add(re.sub(r"^(?:第\d+章|\d+[.．])\s*", "", name).strip())
                if in_outline != entry or (not entry and label in headings):
                    if pending:
                        yield "".join(pending), in_outline
                    pending = []
                in_outline = entry
            pending.append(line)
        if pending:
            yield "".join(pending), in_outline
    elif extension in {".md", ".pdf"} and len(text) > CHUNK_SIZE:
        for part in re.split(r"(?m)(?=^(?:#{1,6}[ \t]+|第\d+章[ \t　]+))", text):
            yield part, False
    else:
        yield text, False


def split_document(document: Document) -> list[Document]:
    """目次と表は改行を優先し、上限を超えた行だけを文字単位で分割する"""

    extension = document.metadata.get("extension")
    body = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    rows = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, separators=["\n", ""]
    )
    if extension in {".csv", ".xlsx", ".xlsm"}:
        # 先頭のファイル名とシート名を後続の行にも残す。データ行を列名と推定しない
        lines = document.page_content.splitlines(keepends=True)
        n = 1 if extension == ".csv" else 2
        header = "".join(lines[:n])
        if "".join(lines[n:]).strip() and len(header) < CHUNK_SIZE - CHUNK_OVERLAP:
            table = RecursiveCharacterTextSplitter(
                chunk_size=CHUNK_SIZE - len(header),
                chunk_overlap=CHUNK_OVERLAP,
                separators=["\n", ""],
            )
            return [
                Document(page_content=header + part, metadata=document.metadata)
                for part in table.split_text("".join(lines[n:]))
            ]
    chunks = []
    for section, outline in _sections(document.page_content, extension):
        metadata = dict(document.metadata)
        if outline:
            metadata["outline"] = True
        splitter = rows if outline or extension in {".csv", ".xlsx", ".xlsm"} else body
        chunks.extend(splitter.create_documents([section], [metadata]))
    return chunks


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
