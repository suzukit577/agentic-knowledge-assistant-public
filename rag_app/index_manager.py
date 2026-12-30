"""Build a search index per document version and activate it only when complete."""

import shutil
from pathlib import Path
from tempfile import mkdtemp
from uuid import uuid4

from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from rag_app.document_loading import (
    CHUNKING_VERSION,
    RECURSIVE_VERSION,
    load_and_split_snapshot,
    split_recursive_baseline,
)
from rag_app.index_state import (
    DEFAULT_EMBEDDING_MODEL,
    IndexFingerprint,
    build_index_fingerprint,
    index_matches,
    write_index_state,
)
from rag_app.settings import INDEX_DIR
from rag_app.vector_store import NumpyVectorStore
from rag_app.workspace_models import DocumentWorkspaceSnapshot


def index_path(root: Path, version: str) -> Path:
    """Keep legacy evaluations from replacing the normal startup index."""
    return (
        root.with_name(root.name + "-recursive-v1")
        if version == RECURSIVE_VERSION
        else root
    )


def get_vector_store(
    snapshot: DocumentWorkspaceSnapshot,
    api_key: str | None = None,
    *,
    index_directory: Path = INDEX_DIR,
    embeddings: Embeddings | None = None,
    chunking_version: str = CHUNKING_VERSION,
) -> NumpyVectorStore:
    """Load a complete matching index or rebuild it from the snapshot."""

    if chunking_version not in {CHUNKING_VERSION, RECURSIVE_VERSION}:
        raise ValueError("unknown_chunking_version")
    index_directory = index_path(index_directory, chunking_version)
    resolved_embeddings = embeddings or _openai_embeddings(api_key)
    fingerprint = build_index_fingerprint(
        snapshot.snapshot_id, chunking_version=chunking_version
    )
    if index_matches(index_directory, fingerprint):
        try:
            return NumpyVectorStore.load(index_directory, resolved_embeddings)
        except (OSError, ValueError) as error:
            # Rebuild a corrupt index even when its state matches to keep invalid data out of answers.
            print(f"rebuild vector index: error_type={type(error).__name__}")

    chunks = (
        split_recursive_baseline(snapshot)
        if chunking_version == RECURSIVE_VERSION
        else load_and_split_snapshot(snapshot)
    )
    if not chunks:
        raise RuntimeError("検索indexへ登録できる文書がありません。")
    vector_store = NumpyVectorStore.from_documents(
        documents=chunks,
        embedding=resolved_embeddings,
        batch_size=100,
    )
    _save_and_install(vector_store, fingerprint, index_directory)
    return vector_store


def _openai_embeddings(api_key: str | None) -> OpenAIEmbeddings:
    if not api_key:
        raise ValueError("OPENAI_API_KEYが必要です")
    return OpenAIEmbeddings(
        api_key=api_key,
        model=DEFAULT_EMBEDDING_MODEL,
        chunk_size=100,
        max_retries=5,
        request_timeout=120,
    )


def _save_and_install(
    vector_store: NumpyVectorStore,
    fingerprint: IndexFingerprint,
    destination: Path,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(
        mkdtemp(prefix=f".{destination.name}.building-", dir=destination.parent)
    )
    try:
        vector_store.save(staging)
        write_index_state(staging, fingerprint)
        _install(staging, destination)
    except Exception:
        _remove_path(staging)
        raise


def _install(staging: Path, destination: Path) -> None:
    if not (destination.exists() or destination.is_symlink()):
        staging.replace(destination)
        return
    backup = destination.parent / f".{destination.name}.backup-{uuid4().hex}"
    destination.replace(backup)
    try:
        staging.replace(destination)
    except Exception:
        backup.replace(destination)
        raise
    try:
        _remove_path(backup)
    except OSError as error:
        # A backup cleanup failure leaves the installed index valid and need not stop startup.
        print(f"skip index backup cleanup: error_type={type(error).__name__}")


def _remove_path(path: Path) -> None:
    """Delete only index paths owned by this feature without following symlinks."""

    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


__all__ = ["IndexFingerprint", "build_index_fingerprint", "get_vector_store"]
