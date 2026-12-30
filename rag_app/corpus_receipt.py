"""Record retrieved documents and recheck the integrity of stored files."""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rag_app.corpus_download import CorpusIntegrityError
from rag_app.corpus_manifest_models import CorpusManifest

_RECEIPT_FIELDS = {
    "schema_version",
    "corpus_id",
    "corpus_version",
    "manifest_sha256",
    "retrieved_at",
    "snapshot_id",
    "artifacts",
}
_ARTIFACT_FIELDS = {
    "logical_id",
    "source_path",
    "actual_size",
    "actual_sha256",
    "documents",
}
_FILE_FIELDS = {"path", "size", "sha256"}


@dataclass(frozen=True)
class InstalledFile:
    """Path relative to the installation root with measured integrity information."""

    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class InstalledArtifact:
    """Mapping from a downloaded asset to extracted documents used for answers."""

    logical_id: str
    source_path: str
    actual_size: int
    actual_sha256: str
    documents: tuple[InstalledFile, ...]


@dataclass(frozen=True)
class CorpusReceipt:
    """Local receipt identifying a manifest and its set of files."""

    corpus_id: str
    corpus_version: str
    manifest_sha256: str
    retrieved_at: str
    snapshot_id: str
    artifacts: tuple[InstalledArtifact, ...]


def write_receipt(
    root: Path,
    manifest: CorpusManifest,
    artifacts: tuple[InstalledArtifact, ...],
) -> CorpusReceipt:
    """Save the receipt and write the integrity marker last."""

    identity = {
        "manifest_sha256": manifest.manifest_sha256,
        "artifacts": [asdict(artifact) for artifact in artifacts],
    }
    canonical = json.dumps(
        identity,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    snapshot_id = f"snap_{hashlib.sha256(canonical).hexdigest()}"
    receipt = CorpusReceipt(
        corpus_id=manifest.corpus_id,
        corpus_version=manifest.corpus_version,
        manifest_sha256=manifest.manifest_sha256,
        retrieved_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        snapshot_id=snapshot_id,
        artifacts=artifacts,
    )
    payload = {"schema_version": 1, **asdict(receipt)}
    (root / "corpus-receipt.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    # Write the marker last so answers cannot use a partial installation.
    (root / ".complete").write_text(snapshot_id + "\n", encoding="utf-8")
    return receipt


def read_manifest_digest(root: Path) -> str:
    """Read only the manifest digest from an existing receipt."""

    payload = _read_payload(root)
    value = payload.get("manifest_sha256")
    if not isinstance(value, str):
        raise CorpusIntegrityError("receipt_manifest_digest_invalid")
    return value


def verify_corpus_root(root: Path, manifest: CorpusManifest) -> CorpusReceipt:
    """Check the receipt and every source and document file against the manifest."""

    payload = _read_payload(root)
    if set(payload) != _RECEIPT_FIELDS or payload.get("schema_version") != 1:
        raise CorpusIntegrityError("receipt_fields_invalid")
    if (
        payload.get("corpus_id") != manifest.corpus_id
        or payload.get("corpus_version") != manifest.corpus_version
        or payload.get("manifest_sha256") != manifest.manifest_sha256
    ):
        raise CorpusIntegrityError("receipt_manifest_mismatch")
    artifacts_raw = payload.get("artifacts")
    if not isinstance(artifacts_raw, list):
        raise CorpusIntegrityError("receipt_artifacts_invalid")
    artifacts = tuple(_parse_artifact(root, value) for value in artifacts_raw)
    expected = {artifact.logical_id: artifact for artifact in manifest.artifacts}
    if {artifact.logical_id for artifact in artifacts} != set(expected):
        raise CorpusIntegrityError("receipt_artifact_set_mismatch")
    for artifact in artifacts:
        source = expected[artifact.logical_id]
        if (
            artifact.actual_size != source.expected_size
            or artifact.actual_sha256 != source.sha256
        ):
            raise CorpusIntegrityError("receipt_artifact_mismatch")
    snapshot_id = payload.get("snapshot_id")
    marker = root / ".complete"
    if not isinstance(snapshot_id, str) or not marker.is_file():
        raise CorpusIntegrityError("corpus_incomplete")
    if marker.read_text(encoding="utf-8").strip() != snapshot_id:
        raise CorpusIntegrityError("complete_marker_mismatch")
    return CorpusReceipt(
        corpus_id=manifest.corpus_id,
        corpus_version=manifest.corpus_version,
        manifest_sha256=manifest.manifest_sha256,
        retrieved_at=str(payload.get("retrieved_at")),
        snapshot_id=snapshot_id,
        artifacts=artifacts,
    )


def _read_payload(root: Path) -> dict[str, Any]:
    path = root / "corpus-receipt.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CorpusIntegrityError("receipt_read_failed") from error
    if not isinstance(payload, dict):
        raise CorpusIntegrityError("receipt_invalid")
    return payload


def _parse_artifact(root: Path, value: Any) -> InstalledArtifact:
    if not isinstance(value, dict) or set(value) != _ARTIFACT_FIELDS:
        raise CorpusIntegrityError("receipt_artifact_invalid")
    documents_raw = value.get("documents")
    if not isinstance(documents_raw, list) or not documents_raw:
        raise CorpusIntegrityError("receipt_documents_invalid")
    documents = tuple(_parse_file(root, item) for item in documents_raw)
    source_path, source_size, source_digest = _verified_file(root, value)
    logical_id = value.get("logical_id")
    if not isinstance(logical_id, str):
        raise CorpusIntegrityError("receipt_logical_id_invalid")
    return InstalledArtifact(
        logical_id=logical_id,
        source_path=source_path,
        actual_size=source_size,
        actual_sha256=source_digest,
        documents=documents,
    )


def _parse_file(root: Path, value: Any) -> InstalledFile:
    if not isinstance(value, dict) or set(value) != _FILE_FIELDS:
        raise CorpusIntegrityError("receipt_file_invalid")
    path, size, digest = _verified_file(root, value)
    return InstalledFile(path, size, digest)


def _verified_file(root: Path, value: dict[str, Any]) -> tuple[str, int, str]:
    raw_path = value.get("path", value.get("source_path"))
    size = value.get("size", value.get("actual_size"))
    digest = value.get("sha256", value.get("actual_sha256"))
    if (
        not isinstance(raw_path, str)
        or not isinstance(size, int)
        or not isinstance(digest, str)
    ):
        raise CorpusIntegrityError("receipt_file_fields_invalid")
    candidate = root / raw_path
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root.resolve())
    except (OSError, ValueError) as error:
        raise CorpusIntegrityError("receipt_file_path_invalid") from error
    if candidate.is_symlink() or not resolved.is_file():
        raise CorpusIntegrityError("receipt_file_not_regular")
    actual_digest, actual_size = _hash_file(resolved)
    if actual_size != size or actual_digest != digest:
        raise CorpusIntegrityError("receipt_file_checksum_mismatch")
    return raw_path, size, digest


def _hash_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            digest.update(chunk)
    return digest.hexdigest(), size
