"""Define immutable public manifest data independently of the loader."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ArchivePolicy:
    """Limits on ZIP extraction and permitted formats."""

    allowed_extensions: tuple[str, ...]
    max_entries: int
    max_member_bytes: int
    max_total_bytes: int
    max_compression_ratio: float


@dataclass(frozen=True)
class ManifestArtifact:
    """One file available for download from an official source."""

    logical_id: str
    title: str
    role: str
    source_url: str
    source_updated_at: str
    file_name: str
    media_type: str
    sha256: str
    expected_size: int
    max_download_bytes: int
    archive_policy: ArchivePolicy | None


@dataclass(frozen=True)
class CorpusManifest:
    """Define the source, version, terms and file selection for a corpus reviewed in Git."""

    corpus_id: str
    corpus_version: str
    title: str
    landing_page_url: str
    publisher: str
    license_name: str
    license_url: str
    attribution: str
    modified_notice: str
    artifacts: tuple[ManifestArtifact, ...]
    manifest_sha256: str
