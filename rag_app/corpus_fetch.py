"""Prepare public material in temporary storage and activate it only when complete."""

import shutil
from pathlib import Path
from uuid import uuid4

from rag_app.corpus_archive import extract_archive
from rag_app.corpus_download import (
    CorpusFetchError,
    CorpusIntegrityError,
    download_artifact,
)
from rag_app.corpus_manifest_models import CorpusManifest, ManifestArtifact
from rag_app.corpus_receipt import (
    CorpusReceipt,
    InstalledArtifact,
    InstalledFile,
    read_manifest_digest,
    verify_corpus_root,
    write_receipt,
)


def fetch_corpus(
    manifest: CorpusManifest,
    destination: Path,
    *,
    opener=None,
) -> CorpusReceipt:
    """Reuse matching manifests and install updates atomically."""

    destination.mkdir(parents=True, exist_ok=True)
    current = destination / "current"
    if current.is_symlink():
        raise CorpusIntegrityError("current_directory_unsafe")
    if current.exists():
        current_digest = read_manifest_digest(current)
        if current_digest == manifest.manifest_sha256:
            return verify_corpus_root(current, manifest)
    staging = destination / f".staging-{uuid4().hex}"
    try:
        staging.mkdir()
        installed = tuple(
            _install_artifact(staging, artifact, opener=opener)
            for artifact in manifest.artifacts
        )
        write_receipt(staging, manifest, installed)
        verify_corpus_root(staging, manifest)
        _replace_current(destination, staging)
        return verify_corpus_root(current, manifest)
    except Exception:
        _remove_owned_directory(staging)
        raise


def verify_installed_corpus(
    manifest: CorpusManifest,
    destination: Path,
) -> CorpusReceipt:
    """Recheck the current corpus offline."""

    return verify_corpus_root(destination / "current", manifest)


def _install_artifact(
    staging: Path,
    artifact: ManifestArtifact,
    *,
    opener,
) -> InstalledArtifact:
    if artifact.media_type == "application/pdf":
        relative = Path("documents") / artifact.logical_id / artifact.file_name
        downloaded = download_artifact(
            artifact,
            staging / relative,
            opener=opener,
        )
        document = InstalledFile(
            path=relative.as_posix(),
            size=downloaded.size,
            sha256=downloaded.sha256,
        )
        return InstalledArtifact(
            logical_id=artifact.logical_id,
            source_path=relative.as_posix(),
            actual_size=downloaded.size,
            actual_sha256=downloaded.sha256,
            documents=(document,),
        )
    source_relative = Path("artifacts") / artifact.file_name
    downloaded = download_artifact(
        artifact,
        staging / source_relative,
        opener=opener,
    )
    if artifact.archive_policy is None:
        raise CorpusIntegrityError("archive_policy_missing")
    document_root = Path("documents") / artifact.logical_id
    extracted = extract_archive(
        downloaded.path,
        staging / document_root,
        artifact.archive_policy,
    )
    documents = tuple(
        InstalledFile(
            path=(document_root / item.relative_path).as_posix(),
            size=item.size,
            sha256=item.sha256,
        )
        for item in extracted
    )
    return InstalledArtifact(
        logical_id=artifact.logical_id,
        source_path=source_relative.as_posix(),
        actual_size=downloaded.size,
        actual_sha256=downloaded.sha256,
        documents=documents,
    )


def _replace_current(destination: Path, staging: Path) -> None:
    current = destination / "current"
    backup = destination / f".backup-{uuid4().hex}"
    moved_current = False
    try:
        if current.exists():
            current.replace(backup)
            moved_current = True
        staging.replace(current)
    except OSError as error:
        if moved_current and backup.exists() and not current.exists():
            backup.replace(current)
        raise CorpusFetchError("corpus_install_failed") from error
    _remove_owned_directory(backup)


def _remove_owned_directory(path: Path) -> None:
    # Limit cleanup to direct children created by the fetcher with UUIDs to protect user documents.
    if not path.exists() and not path.is_symlink():
        return
    if path.is_symlink():
        path.unlink()
        return
    shutil.rmtree(path)


__all__ = [
    "CorpusFetchError",
    "CorpusIntegrityError",
    "fetch_corpus",
    "verify_installed_corpus",
]
