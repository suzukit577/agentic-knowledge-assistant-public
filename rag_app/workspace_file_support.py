"""Define eligible formats and minimum checks before reading files."""

import hashlib
import json
import unicodedata
import zipfile
from pathlib import Path

from rag_app.workspace_models import (
    DocumentCapability,
    DocumentRecord,
    DocumentWorkspaceSnapshot,
)

_TEXT_EXTENSIONS = {".csv", ".json", ".md", ".py", ".txt", ".yaml", ".yml"}
_OFFICE_EXTENSIONS = {".docx", ".pptx", ".xlsx", ".xlsm"}
_IMAGE_EXTENSIONS = {".jpeg", ".jpg", ".png"}
SUPPORTED_EXTENSIONS = (
    _TEXT_EXTENSIONS | _OFFICE_EXTENSIONS | _IMAGE_EXTENSIONS | {".ipynb", ".pdf"}
)
MAX_TEXT_DOCUMENT_BYTES = 16 * 1024 * 1024
MAX_DOCUMENT_BYTES = 64 * 1024 * 1024
MAX_OFFICE_MEMBERS = 5_000
MAX_OFFICE_MEMBER_BYTES = 64 * 1024 * 1024
MAX_OFFICE_EXPANDED_BYTES = 256 * 1024 * 1024
MAX_OFFICE_COMPRESSION_RATIO = 200


class DocumentVersionMismatchError(ValueError):
    """A source file differs from the startup snapshot."""


def verify_document_version(record: DocumentRecord) -> None:
    """Check the source against its snapshot before exposing it."""

    try:
        if record.local_path.is_symlink() or not record.local_path.is_file():
            raise DocumentVersionMismatchError(
                "資料が起動後に変更されました。アプリを再起動してください"
            )
        stat = record.local_path.stat()
        expected = (record.device, record.inode, record.file_size, record.modified_ns)
        current = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
        if all(value is not None for value in expected) and current == expected:
            return
        digest = hashlib.sha256()
        with record.local_path.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
        if digest.hexdigest() == record.sha256:
            return
    except OSError as error:
        raise DocumentVersionMismatchError(
            "資料が起動後に変更されました。アプリを再起動してください"
        ) from error
    raise DocumentVersionMismatchError(
        "資料が起動後に変更されました。アプリを再起動してください"
    )


def count_stale_documents(snapshot: DocumentWorkspaceSnapshot) -> int:
    """Count documents that differ from the current snapshot for the health check."""

    stale = 0
    for record in snapshot.documents:
        try:
            verify_document_version(record)
        except DocumentVersionMismatchError:
            stale += 1
    return stale


_CAPABILITIES = {
    ".csv": {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TABLE_ANALYSIS,
        DocumentCapability.DETERMINISTIC_CALCULATION,
    },
    ".docx": {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TEXT_INSPECTION,
        DocumentCapability.STYLE_INSPECTION,
        DocumentCapability.IMAGE_INSPECTION,
        DocumentCapability.MULTI_DOCUMENT_COMPARISON,
    },
    ".ipynb": {
        DocumentCapability.NOTEBOOK_INSPECTION,
        DocumentCapability.IMAGE_INSPECTION,
    },
    ".pdf": {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TEXT_INSPECTION,
        DocumentCapability.STYLE_INSPECTION,
        DocumentCapability.IMAGE_INSPECTION,
        DocumentCapability.MULTI_DOCUMENT_COMPARISON,
    },
    ".pptx": {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TEXT_INSPECTION,
        DocumentCapability.STYLE_INSPECTION,
        DocumentCapability.IMAGE_INSPECTION,
        DocumentCapability.MULTI_DOCUMENT_COMPARISON,
    },
    ".xlsx": {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TABLE_ANALYSIS,
        DocumentCapability.DETERMINISTIC_CALCULATION,
        DocumentCapability.MULTI_DOCUMENT_COMPARISON,
    },
    ".xlsm": {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TABLE_ANALYSIS,
        DocumentCapability.DETERMINISTIC_CALCULATION,
        DocumentCapability.MULTI_DOCUMENT_COMPARISON,
    },
}

for _extension in (".json", ".md", ".py", ".txt", ".yaml", ".yml"):
    _CAPABILITIES[_extension] = {
        DocumentCapability.SEMANTIC_SEARCH,
        DocumentCapability.TEXT_INSPECTION,
        DocumentCapability.MULTI_DOCUMENT_COMPARISON,
    }
for _extension in _IMAGE_EXTENSIONS:
    _CAPABILITIES[_extension] = {DocumentCapability.IMAGE_INSPECTION}

_MEDIA_TYPES = {
    ".csv": "text/csv",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".ipynb": "application/x-ipynb+json",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".json": "application/json",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".py": "text/x-python",
    ".txt": "text/plain",
    ".xlsm": "application/vnd.ms-excel.sheet.macroenabled.12",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
}


def document_support(path: Path) -> tuple[str, frozenset[DocumentCapability]] | None:
    """Return the media type and capability for supported files that pass read checks."""

    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS or not _has_bounded_size(path, extension):
        return None
    if not _has_valid_container(path, extension):
        return None
    return _MEDIA_TYPES[extension], frozenset(_CAPABILITIES[extension])


def is_hidden_or_temporary(relative_path: Path) -> bool:
    """Exclude editor artifacts and hidden files from answer sources."""

    for part in relative_path.parts:
        normalized = unicodedata.normalize("NFKC", part)
        if normalized.startswith((".", "~$")) or normalized.endswith((".lock", ".tmp")):
            return True
    return False


def _has_valid_container(path: Path, extension: str) -> bool:
    try:
        if extension == ".pdf":
            with path.open("rb") as source:
                return source.read(5) == b"%PDF-"
        if extension in _OFFICE_EXTENSIONS:
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                if not _bounded_office_members(infos):
                    return False
                return "[Content_Types].xml" in archive.namelist()
        if extension == ".ipynb":
            payload = json.loads(path.read_text(encoding="utf-8"))
            return isinstance(payload, dict) and isinstance(payload.get("cells"), list)
        if extension == ".json":
            json.loads(path.read_text(encoding="utf-8"))
            return True
        if extension in _TEXT_EXTENSIONS:
            path.read_text(encoding="utf-8")
            return True
        if extension == ".png":
            with path.open("rb") as source:
                return source.read(8) == b"\x89PNG\r\n\x1a\n"
        if extension in {".jpg", ".jpeg"}:
            with path.open("rb") as source:
                return source.read(3) == b"\xff\xd8\xff"
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, zipfile.BadZipFile):
        return False
    return False


def _has_bounded_size(path: Path, extension: str) -> bool:
    try:
        size = path.stat().st_size
    except OSError:
        return False
    limit = (
        MAX_TEXT_DOCUMENT_BYTES
        if extension in _TEXT_EXTENSIONS or extension == ".ipynb"
        else MAX_DOCUMENT_BYTES
    )
    return 0 < size <= limit


def _bounded_office_members(infos: list[zipfile.ZipInfo]) -> bool:
    if len(infos) > MAX_OFFICE_MEMBERS:
        return False
    total_size = 0
    for info in infos:
        if info.is_dir():
            continue
        if info.file_size > MAX_OFFICE_MEMBER_BYTES:
            return False
        total_size += info.file_size
        if total_size > MAX_OFFICE_EXPANDED_BYTES:
            return False
        compressed = max(info.compress_size, 1)
        if info.file_size / compressed > MAX_OFFICE_COMPRESSION_RATIO:
            return False
    return True
