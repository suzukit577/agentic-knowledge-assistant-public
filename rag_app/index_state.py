"""検索索引を再利用できる条件と、その状態ファイルを管理する"""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from rag_app.document_loading import CHUNKING_VERSION, LOADER_VERSION

INDEX_STATE_FILE = "index-state.json"
INDEX_COMPLETE_FILE = ".complete"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-large"
DEFAULT_EMBEDDING_DIMENSIONS = 3072


@dataclass(frozen=True)
class IndexFingerprint:
    """Snapshotと検索前処理を一意に表す再利用条件"""

    snapshot_id: str
    embedding_model: str
    embedding_dimensions: int
    chunking_version: str
    loader_version: str
    fingerprint: str


def build_index_fingerprint(
    snapshot_id: str,
    *,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    embedding_dimensions: int = DEFAULT_EMBEDDING_DIMENSIONS,
    chunking_version: str = CHUNKING_VERSION,
    loader_version: str = LOADER_VERSION,
) -> IndexFingerprint:
    """再利用へ影響する全設定からstable digestを作る"""

    identity = {
        "snapshot_id": snapshot_id,
        "embedding_model": embedding_model,
        "embedding_dimensions": embedding_dimensions,
        "chunking_version": chunking_version,
        "loader_version": loader_version,
    }
    canonical = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    return IndexFingerprint(
        **identity,
        fingerprint=hashlib.sha256(canonical).hexdigest(),
    )


def index_matches(directory: Path, expected: IndexFingerprint) -> bool:
    """完成markerと厳格なstateが期待指紋に一致するか返す"""

    try:
        marker = (directory / INDEX_COMPLETE_FILE).read_text(encoding="utf-8").strip()
        payload: Any = json.loads(
            (directory / INDEX_STATE_FILE).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    expected_payload = {"schema_version": 1, **asdict(expected)}
    return marker == expected.fingerprint and payload == expected_payload


def write_index_state(directory: Path, state: IndexFingerprint) -> None:
    """Staging内でstateを書き、完成markerを最後に確定する"""

    payload = {"schema_version": 1, **asdict(state)}
    (directory / INDEX_STATE_FILE).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    # dataとstateが揃うまでcompleteを作らず、途中成果をload対象にしない
    (directory / INDEX_COMPLETE_FILE).write_text(
        state.fingerprint + "\n",
        encoding="utf-8",
    )
