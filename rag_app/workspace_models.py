"""Define shared document records and public fields for a single snapshot."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from urllib.parse import urlparse

_DOCUMENT_ID_PATTERN = re.compile(r"^doc_[0-9a-f]{32,64}$")
_SNAPSHOT_ID_PATTERN = re.compile(r"^snap_[0-9a-f]{32,64}$")
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class DocumentCapability(StrEnum):
    """Read-only capability exposed to the planner."""

    SEMANTIC_SEARCH = "semantic_search"
    TEXT_INSPECTION = "text_inspection"
    TABLE_ANALYSIS = "table_analysis"
    STYLE_INSPECTION = "style_inspection"
    IMAGE_INSPECTION = "image_inspection"
    NOTEBOOK_INSPECTION = "notebook_inspection"
    MULTI_DOCUMENT_COMPARISON = "multi_document_comparison"
    DETERMINISTIC_CALCULATION = "deterministic_calculation"


@dataclass(frozen=True)
class PublicDocument:
    """Document metadata permitted in HTTP responses and model requests."""

    document_id: str
    title: str
    collection: str
    role: str
    extension: str
    publisher: str | None
    source_url: str | None
    license_name: str | None
    license_url: str | None
    capabilities: tuple[str, ...]


@dataclass(frozen=True)
class PublicSource:
    """Minimal source reference for answers and conversation history."""

    document_id: str
    title: str
    publisher: str | None = None
    source_url: str | None = None
    locator: str | None = None


@dataclass(frozen=True)
class DocumentRecord:
    """Backend-only mapping between paths and public metadata."""

    document_id: str
    snapshot_id: str
    local_path: Path
    relative_path: Path
    title: str
    collection: str
    role: str
    extension: str
    media_type: str
    sha256: str
    capabilities: frozenset[DocumentCapability]
    publisher: str | None = None
    source_url: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    file_size: int | None = None
    modified_ns: int | None = None
    device: int | None = None
    inode: int | None = None

    def __post_init__(self) -> None:
        if not _DOCUMENT_ID_PATTERN.fullmatch(self.document_id):
            raise ValueError("document_id must be an opaque digest")
        if not _SNAPSHOT_ID_PATTERN.fullmatch(self.snapshot_id):
            raise ValueError("snapshot_id must be an opaque digest")
        if not self.local_path.is_absolute():
            raise ValueError("local_path must be absolute")
        if self.relative_path.is_absolute() or ".." in self.relative_path.parts:
            raise ValueError("relative_path must stay inside the workspace")
        if (
            not self.title.strip()
            or not self.collection.strip()
            or not self.role.strip()
        ):
            raise ValueError("public document labels must not be blank")
        if self.extension != self.extension.lower() or not self.extension.startswith(
            "."
        ):
            raise ValueError("extension must be lowercase and start with a dot")
        if not _SHA256_PATTERN.fullmatch(self.sha256):
            raise ValueError("sha256 must be lowercase hexadecimal")
        if not self.capabilities:
            raise ValueError("at least one document capability is required")
        stat_values = (self.file_size, self.modified_ns, self.device, self.inode)
        if any(value is not None for value in stat_values) and not all(
            isinstance(value, int) and value >= 0 for value in stat_values
        ):
            raise ValueError("file identity fields must be non-negative integers")
        _validate_https_url(self.source_url, "source_url")
        _validate_https_url(self.license_url, "license_url")

    def to_public(self) -> PublicDocument:
        """Return public metadata without internal paths or digests."""

        # Restrict public fields to a dedicated model to prevent new internal fields from leaking paths.
        return PublicDocument(
            document_id=self.document_id,
            title=self.title,
            collection=self.collection,
            role=self.role,
            extension=self.extension,
            publisher=self.publisher,
            source_url=self.source_url,
            license_name=self.license_name,
            license_url=self.license_url,
            capabilities=tuple(
                sorted(capability.value for capability in self.capabilities)
            ),
        )


@dataclass(frozen=True)
class DocumentWorkspaceSnapshot:
    """Documents resolvable throughout a request from a fixed snapshot."""

    snapshot_id: str
    created_at: str
    documents: tuple[DocumentRecord, ...]
    user_root_fingerprint: str
    _documents_by_id: Mapping[str, DocumentRecord] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if not _SNAPSHOT_ID_PATTERN.fullmatch(self.snapshot_id):
            raise ValueError("snapshot_id must be an opaque digest")
        if not _SHA256_PATTERN.fullmatch(self.user_root_fingerprint):
            raise ValueError("user_root_fingerprint must be a SHA-256 digest")
        documents_by_id: dict[str, DocumentRecord] = {}
        for document in self.documents:
            if document.snapshot_id != self.snapshot_id:
                raise ValueError("all documents must belong to the snapshot")
            if document.document_id in documents_by_id:
                raise ValueError("document_id must be unique within a snapshot")
            documents_by_id[document.document_id] = document
        # Use MappingProxyType to prevent tools from modifying snapshot mappings.
        object.__setattr__(
            self,
            "_documents_by_id",
            MappingProxyType(documents_by_id),
        )

    def resolve(self, document_id: str) -> DocumentRecord:
        """Resolve an opaque ID exclusively within the snapshot."""

        return self._documents_by_id[document_id]

    @property
    def public_documents(self) -> tuple[PublicDocument, ...]:
        """Return public documents in stable order."""

        return tuple(document.to_public() for document in self.documents)


def _validate_https_url(value: str | None, field_name: str) -> None:
    """Require HTTPS only when an external link is present."""

    if value is None:
        return
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"{field_name} must use HTTPS")
