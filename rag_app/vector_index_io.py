"""Store and verify NumPy search indexes without pickle."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from langchain_core.documents import Document
from numpy.typing import NDArray

STORE_FORMAT = "numpy-vector-store"
STORE_VERSION = 1
VECTORS_FILE = "vectors.npy"
DOCUMENTS_FILE = "documents.jsonl"
MANIFEST_FILE = "manifest.json"


def save_index(
    directory: Path,
    documents: Sequence[Document],
    vectors: NDArray[np.float32],
) -> None:
    """Write data files atomically before committing the manifest."""

    directory.mkdir(parents=True, exist_ok=True)
    vectors_path = directory / VECTORS_FILE
    documents_path = directory / DOCUMENTS_FILE
    _atomic_save_vectors(vectors_path, vectors)
    _atomic_save_documents(documents_path, documents)
    manifest = {
        "format": STORE_FORMAT,
        "version": STORE_VERSION,
        "count": len(documents),
        "dimension": int(vectors.shape[1]),
        "shape": list(vectors.shape),
        "dtype": "float32",
        "metric": "squared_l2",
        "vectors_sha256": _sha256(vectors_path),
        "documents_sha256": _sha256(documents_path),
    }
    _atomic_save_json(directory / MANIFEST_FILE, manifest)


def load_index(directory: Path) -> tuple[list[Document], NDArray[np.float32]]:
    """Check the checksum, manifest and shape before returning documents and vectors."""

    manifest = _load_manifest(directory / MANIFEST_FILE)
    _validate_manifest(manifest)
    vectors_path = directory / VECTORS_FILE
    documents_path = directory / DOCUMENTS_FILE
    if not vectors_path.is_file() or not documents_path.is_file():
        raise ValueError("Vector Storeを構成するファイルが不足しています")
    if _sha256(vectors_path) != manifest["vectors_sha256"]:
        raise ValueError("vectors.npyの内容がmanifestと一致しません")
    if _sha256(documents_path) != manifest["documents_sha256"]:
        raise ValueError("documents.jsonlの内容がmanifestと一致しません")
    try:
        # Reject object arrays to prevent code execution during pickle loading.
        vectors = np.load(vectors_path, allow_pickle=False)
    except (OSError, ValueError, EOFError) as error:
        raise ValueError("vectors.npyを安全に読み込めませんでした") from error
    documents = _load_documents(documents_path)
    expected_shape = (manifest["count"], manifest["dimension"])
    if tuple(manifest["shape"]) != expected_shape:
        raise ValueError("manifest内のshape/count/dimensionが一致しません")
    if vectors.shape != expected_shape:
        raise ValueError("vectors.npyのshapeがmanifestと一致しません")
    if vectors.dtype != np.dtype(np.float32):
        raise ValueError("vectors.npyのdtypeはfloat32である必要があります")
    if len(documents) != manifest["count"]:
        raise ValueError("文書数がmanifestのcountと一致しません")
    return documents, vectors


def _atomic_save_vectors(path: Path, vectors: NDArray[np.float32]) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            np.save(temporary, vectors, allow_pickle=False)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _atomic_save_documents(path: Path, documents: Sequence[Document]) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            for document in documents:
                record = {
                    "id": document.id,
                    "page_content": document.page_content,
                    "metadata": document.metadata,
                }
                temporary.write(
                    json.dumps(
                        record,
                        ensure_ascii=False,
                        allow_nan=False,
                        separators=(",", ":"),
                    )
                    + "\n"
                )
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _atomic_save_json(path: Path, value: dict[str, Any]) -> None:
    encoded = (
        json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
        + "\n"
    ).encode("utf-8")
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(encoded)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _load_manifest(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("manifest.jsonを読み込めませんでした") from error
    if not isinstance(value, dict):
        raise TypeError("manifest.jsonのrootはobjectである必要があります")
    return value


def _validate_manifest(manifest: dict[str, Any]) -> None:
    required = {
        "format",
        "version",
        "count",
        "dimension",
        "shape",
        "dtype",
        "metric",
        "vectors_sha256",
        "documents_sha256",
    }
    if set(manifest) != required:
        raise ValueError("manifest.jsonのfield構成が不正です")
    if manifest["format"] != STORE_FORMAT:
        raise ValueError("未対応のVector Store formatです")
    if type(manifest["version"]) is not int or manifest["version"] != STORE_VERSION:
        raise ValueError("未対応のVector Store versionです")
    if type(manifest["count"]) is not int or manifest["count"] < 1:
        raise ValueError("manifestのcountが不正です")
    if type(manifest["dimension"]) is not int or manifest["dimension"] < 1:
        raise ValueError("manifestのdimensionが不正です")
    if (
        not isinstance(manifest["shape"], list)
        or len(manifest["shape"]) != 2
        or any(type(value) is not int for value in manifest["shape"])
    ):
        raise ValueError("manifestのshapeが不正です")
    if manifest["dtype"] != "float32" or manifest["metric"] != "squared_l2":
        raise ValueError("未対応のVector Store dtypeまたはmetricです")
    for field in ("vectors_sha256", "documents_sha256"):
        value = manifest[field]
        if (
            not isinstance(value, str)
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
        ):
            raise ValueError(f"manifestの{field}が不正です")


def _load_documents(path: Path) -> list[Document]:
    documents = []
    try:
        with path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"documents.jsonlの{line_number}行目が不正です"
                    ) from error
                if not isinstance(record, dict) or set(record) != {
                    "id",
                    "page_content",
                    "metadata",
                }:
                    raise ValueError(
                        f"documents.jsonlの{line_number}行目のfield構成が不正です"
                    )
                if record["id"] is not None and not isinstance(record["id"], str):
                    raise ValueError(
                        f"documents.jsonlの{line_number}行目のidが不正です"
                    )
                if not isinstance(record["page_content"], str) or not isinstance(
                    record["metadata"], dict
                ):
                    raise TypeError(
                        f"documents.jsonlの{line_number}行目の本文またはmetadataが不正です"
                    )
                documents.append(
                    Document(
                        id=record["id"],
                        page_content=record["page_content"],
                        metadata=record["metadata"],
                    )
                )
    except (OSError, UnicodeError) as error:
        raise ValueError("documents.jsonlを読み込めませんでした") from error
    return documents


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
