"""Read documents by format and split them into searchable chunks."""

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
    """Load a record and attach public provenance without paths."""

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
    # Third-party loaders raise different exceptions across formats. Handle them per document
    # so one parsing failure cannot prevent the entire workspace from starting.
    except Exception as error:  # noqa: BLE001
        # Log only the opaque ID and exception type to keep parser paths private.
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
        # Rebuild metadata from allowed fields because loader metadata can include absolute paths.
        document.metadata = {**base_metadata, **locators}
    return documents


def load_snapshot_documents(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """Load only snapshot documents supported by semantic search."""

    documents: list[Document] = []
    for record in snapshot.documents:
        documents.extend(load_document(record))
    return documents


def split_recursive_baseline(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """Reproduce the chunking from 418e966 for comparison with the current ranking."""
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    ).split_documents(load_snapshot_documents(snapshot))


def load_and_split_snapshot(snapshot: DocumentWorkspaceSnapshot) -> list[Document]:
    """Keep each chunk within a single page, worksheet or slide."""

    return [
        chunk
        for doc in load_snapshot_documents(snapshot)
        for chunk in split_document(doc)
    ]


def _sections(text: str, extension: str | None):
    """Separate the Word table of contents and split the body at repeated chapter headings."""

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
    """Split contents and tables at line breaks and divide only oversized lines by character."""

    extension = document.metadata.get("extension")
    body = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    rows = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, separators=["\n", ""]
    )
    if extension in {".csv", ".xlsx", ".xlsm"}:
        # Repeat file and sheet names on later rows without treating data as column names.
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
