"""Build a fixed startup catalog from public sources and user documents."""

import hashlib
import json
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from rag_app.corpus_manifest_models import CorpusManifest
from rag_app.corpus_receipt import CorpusReceipt, verify_corpus_root
from rag_app.workspace_file_support import document_support, is_hidden_or_temporary
from rag_app.workspace_models import DocumentRecord, DocumentWorkspaceSnapshot


@dataclass(frozen=True)
class _DiscoveredDocument:
    """Internal record before the snapshot ID is assigned."""

    local_path: Path
    relative_path: Path
    title: str
    collection: str
    role: str
    extension: str
    media_type: str
    sha256: str
    file_size: int
    modified_ns: int
    device: int
    inode: int
    capabilities: frozenset
    publisher: str | None = None
    source_url: str | None = None
    license_name: str | None = None
    license_url: str | None = None


def discover_workspace(
    manifest: CorpusManifest,
    demo_root: Path,
    user_root: Path,
) -> DocumentWorkspaceSnapshot:
    """Scan the verified corpus and user root once to build the snapshot."""

    receipt = verify_corpus_root(demo_root, manifest)
    demo_documents = _discover_demo_documents(manifest, receipt, demo_root)
    user_documents = _discover_user_documents(user_root)
    discovered = tuple(
        sorted(
            (*demo_documents, *user_documents),
            key=lambda item: _normalized(item.relative_path.as_posix()),
        )
    )
    user_fingerprint = _documents_digest(user_documents)
    snapshot_id = _snapshot_id(receipt.snapshot_id, user_fingerprint, discovered)
    records = tuple(_to_record(item, snapshot_id) for item in discovered)
    return DocumentWorkspaceSnapshot(
        snapshot_id=snapshot_id,
        created_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        documents=records,
        user_root_fingerprint=user_fingerprint,
    )


def _discover_demo_documents(
    manifest: CorpusManifest,
    receipt: CorpusReceipt,
    root: Path,
) -> tuple[_DiscoveredDocument, ...]:
    artifacts = {artifact.logical_id: artifact for artifact in manifest.artifacts}
    documents: list[_DiscoveredDocument] = []
    for installed in receipt.artifacts:
        artifact = artifacts[installed.logical_id]
        for file in installed.documents:
            path = (root / file.path).resolve()
            relative = Path("demo") / manifest.corpus_id / file.path
            support = document_support(path)
            if support is None or is_hidden_or_temporary(relative):
                continue
            media_type, capabilities = support
            digest, stat = _stable_file_state(path)
            if digest != file.sha256:
                raise ValueError("公開資料が検証後に変更されました")
            title = artifact.title if len(installed.documents) == 1 else path.name
            documents.append(
                _DiscoveredDocument(
                    local_path=path,
                    relative_path=relative,
                    title=_display_name(title),
                    collection=manifest.corpus_id,
                    role=artifact.role,
                    extension=path.suffix.lower(),
                    media_type=media_type,
                    sha256=digest,
                    file_size=stat.st_size,
                    modified_ns=stat.st_mtime_ns,
                    device=stat.st_dev,
                    inode=stat.st_ino,
                    capabilities=capabilities,
                    publisher=manifest.publisher,
                    source_url=artifact.source_url,
                    license_name=manifest.license_name,
                    license_url=manifest.license_url,
                )
            )
    return tuple(documents)


def _discover_user_documents(root: Path) -> tuple[_DiscoveredDocument, ...]:
    root.mkdir(parents=True, exist_ok=True)
    resolved_root = root.resolve()
    documents: list[_DiscoveredDocument] = []
    for candidate in sorted(root.rglob("*"), key=lambda path: _normalized(str(path))):
        if candidate.is_symlink() or not candidate.is_file():
            continue
        try:
            resolved = candidate.resolve(strict=True)
            relative = resolved.relative_to(resolved_root)
        except (OSError, ValueError):
            continue
        if is_hidden_or_temporary(relative):
            continue
        support = document_support(resolved)
        if support is None:
            continue
        media_type, capabilities = support
        digest, stat = _stable_file_state(resolved)
        documents.append(
            _DiscoveredDocument(
                local_path=resolved,
                relative_path=Path("user") / relative,
                title=_display_name(resolved.name),
                collection="user-documents",
                role="user_document",
                extension=resolved.suffix.lower(),
                media_type=media_type,
                sha256=digest,
                file_size=stat.st_size,
                modified_ns=stat.st_mtime_ns,
                device=stat.st_dev,
                inode=stat.st_ino,
                capabilities=capabilities,
            )
        )
    return tuple(documents)


def _to_record(item: _DiscoveredDocument, snapshot_id: str) -> DocumentRecord:
    identity = f"{item.collection}\0{item.relative_path.as_posix()}\0{item.sha256}"
    document_id = f"doc_{hashlib.sha256(identity.encode('utf-8')).hexdigest()}"
    return DocumentRecord(
        document_id=document_id,
        snapshot_id=snapshot_id,
        local_path=item.local_path,
        relative_path=item.relative_path,
        title=item.title,
        collection=item.collection,
        role=item.role,
        extension=item.extension,
        media_type=item.media_type,
        sha256=item.sha256,
        capabilities=item.capabilities,
        publisher=item.publisher,
        source_url=item.source_url,
        license_name=item.license_name,
        license_url=item.license_url,
        file_size=item.file_size,
        modified_ns=item.modified_ns,
        device=item.device,
        inode=item.inode,
    )


def _snapshot_id(
    corpus_snapshot_id: str,
    user_fingerprint: str,
    documents: tuple[_DiscoveredDocument, ...],
) -> str:
    identity = {
        "corpus_snapshot_id": corpus_snapshot_id,
        "user_root_fingerprint": user_fingerprint,
        "documents": [
            [item.collection, item.relative_path.as_posix(), item.sha256]
            for item in documents
        ],
    }
    payload = json.dumps(identity, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return f"snap_{hashlib.sha256(payload).hexdigest()}"


def _documents_digest(documents: tuple[_DiscoveredDocument, ...]) -> str:
    digest = hashlib.sha256()
    for item in sorted(documents, key=lambda value: value.relative_path.as_posix()):
        digest.update(item.relative_path.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.sha256.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def _file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _stable_file_state(path: Path):
    """Check file identity before and after hashing to reject changes during snapshot creation."""

    before = path.stat()
    digest = _file_digest(path)
    after = path.stat()
    before_identity = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
    after_identity = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    if before_identity != after_identity:
        raise ValueError("資料がsnapshot作成中に変更されました")
    return digest, after


def _display_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split())[:255]


def _normalized(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()
