"""Load the manifest of permitted public documents with strict validation."""

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from rag_app.corpus_manifest_models import (
    ArchivePolicy,
    CorpusManifest,
    ManifestArtifact,
)
from rag_app.corpus_manifest_validation import (
    ManifestValidationError,
    archive_ratio,
    bounded_integer,
    file_name,
    integer,
    license_url,
    official_url,
    positive_integer,
    strict_object,
    text,
    validate_archive_extensions,
)

_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_ROLES = {
    "guideline",
    "commentary",
    "guidebook",
    "glossary",
    "template_bundle",
    "reference_bundle",
}


def load_manifest(path: Path) -> CorpusManifest:
    """Read the JSON manifest and reject ambiguous settings including unknown fields."""

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ManifestValidationError("manifest_json_invalid") from error
    root = strict_object(
        payload,
        {
            "schema_version",
            "corpus_id",
            "corpus_version",
            "title",
            "landing_page_url",
            "publisher",
            "license_name",
            "license_url",
            "attribution",
            "modified_notice",
            "artifacts",
        },
        "manifest",
    )
    if integer(root["schema_version"], "schema_version") != 1:
        raise ManifestValidationError("manifest_version_unsupported")
    corpus_id = text(root["corpus_id"], "corpus_id", 64)
    if not _ID_PATTERN.fullmatch(corpus_id):
        raise ManifestValidationError("corpus_id_invalid")
    artifacts_raw = root["artifacts"]
    if not isinstance(artifacts_raw, list) or not 1 <= len(artifacts_raw) <= 20:
        raise ManifestValidationError("artifacts_invalid")
    artifacts = tuple(_parse_artifact(item) for item in artifacts_raw)
    if len({artifact.logical_id for artifact in artifacts}) != len(artifacts):
        raise ManifestValidationError("artifact_id_duplicate")
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return CorpusManifest(
        corpus_id=corpus_id,
        corpus_version=text(root["corpus_version"], "corpus_version", 80),
        title=text(root["title"], "title", 160),
        landing_page_url=official_url(root["landing_page_url"], asset=False),
        publisher=text(root["publisher"], "publisher", 100),
        license_name=text(root["license_name"], "license_name", 80),
        license_url=license_url(root["license_url"]),
        attribution=text(root["attribution"], "attribution", 500),
        modified_notice=text(root["modified_notice"], "modified_notice", 500),
        artifacts=artifacts,
        manifest_sha256=hashlib.sha256(canonical).hexdigest(),
    )


def _parse_artifact(value: Any) -> ManifestArtifact:
    artifact = strict_object(
        value,
        {
            "logical_id",
            "title",
            "role",
            "source_url",
            "source_updated_at",
            "file_name",
            "media_type",
            "sha256",
            "expected_size",
            "max_download_bytes",
            "archive_policy",
        },
        "artifact",
    )
    logical_id = text(artifact["logical_id"], "logical_id", 64)
    if not _ID_PATTERN.fullmatch(logical_id):
        raise ManifestValidationError("artifact_id_invalid")
    role = text(artifact["role"], "role", 40)
    if role not in _ROLES:
        raise ManifestValidationError("artifact_role_invalid")
    safe_file_name = file_name(artifact["file_name"])
    media_type = text(artifact["media_type"], "media_type", 80)
    policy = _parse_archive_policy(artifact["archive_policy"])
    if (media_type == "application/zip") != (policy is not None):
        raise ManifestValidationError("archive_policy_media_type_mismatch")
    if media_type not in {"application/pdf", "application/zip"}:
        raise ManifestValidationError("artifact_media_type_invalid")
    digest = text(artifact["sha256"], "sha256", 64)
    if not _SHA256_PATTERN.fullmatch(digest):
        raise ManifestValidationError("artifact_sha256_invalid")
    expected_size = positive_integer(artifact["expected_size"], "expected_size")
    maximum = positive_integer(artifact["max_download_bytes"], "max_download_bytes")
    if expected_size > maximum or maximum > 100 * 1024 * 1024:
        raise ManifestValidationError("artifact_size_limit_invalid")
    updated_at = text(artifact["source_updated_at"], "source_updated_at", 10)
    try:
        date.fromisoformat(updated_at)
    except ValueError as error:
        raise ManifestValidationError("source_updated_at_invalid") from error
    return ManifestArtifact(
        logical_id=logical_id,
        title=text(artifact["title"], "title", 200),
        role=role,
        source_url=official_url(artifact["source_url"], asset=True),
        source_updated_at=updated_at,
        file_name=safe_file_name,
        media_type=media_type,
        sha256=digest,
        expected_size=expected_size,
        max_download_bytes=maximum,
        archive_policy=policy,
    )


def _parse_archive_policy(value: Any) -> ArchivePolicy | None:
    if value is None:
        return None
    policy = strict_object(
        value,
        {
            "allowed_extensions",
            "max_entries",
            "max_member_bytes",
            "max_total_bytes",
            "max_compression_ratio",
        },
        "archive_policy",
    )
    normalized = validate_archive_extensions(policy["allowed_extensions"])
    return ArchivePolicy(
        allowed_extensions=normalized,
        max_entries=bounded_integer(policy["max_entries"], "max_entries", 250),
        max_member_bytes=bounded_integer(
            policy["max_member_bytes"], "max_member_bytes", 100 * 1024 * 1024
        ),
        max_total_bytes=bounded_integer(
            policy["max_total_bytes"], "max_total_bytes", 500 * 1024 * 1024
        ),
        max_compression_ratio=archive_ratio(policy["max_compression_ratio"]),
    )


__all__ = [
    "ArchivePolicy",
    "CorpusManifest",
    "ManifestArtifact",
    "ManifestValidationError",
    "load_manifest",
]
