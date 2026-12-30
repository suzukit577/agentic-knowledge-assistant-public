"""Convert history rows and retain only source fields suitable for storage."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from rag_app.conversation_models import ConversationSummary, StoredSource, StoredTurn

MAX_TITLE_CHARS = 80
MAX_SOURCE_TITLE_CHARS = 255
MAX_SOURCE_LOCATOR_CHARS = 160
ABSOLUTE_PATH_IN_TEXT = re.compile(r"(?:^|\s)(?:/|[A-Za-z]:[\\/])")


def summary_from_row(row: sqlite3.Row) -> ConversationSummary:
    return ConversationSummary(
        conversation_id=row["conversation_id"],
        title=row["title"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        turn_count=row["turn_count"],
        snapshot_id=row["snapshot_id"],
    )


def turn_from_row(row: sqlite3.Row) -> StoredTurn:
    return StoredTurn(
        conversation_id=row["conversation_id"],
        turn_id=row["turn_id"],
        request_id=row["request_id"],
        question=row["question"],
        standalone_question=row["standalone_question"],
        snapshot_id=row["snapshot_id"],
        answer=row["answer"],
        outcome=row["outcome"],
        route=row["route"],
        verifier_status=row["verifier_status"],
        sources=deserialize_sources(row["sources_json"]),
        elapsed_ms=row["elapsed_ms"],
        created_at=row["created_at"],
    )


def serialize_sources(sources: Sequence[StoredSource]) -> str:
    return json.dumps(
        [
            {
                "document_id": source.document_id,
                "title": source.title,
                "publisher": source.publisher,
                "source_url": source.source_url,
                "locator": source.locator,
            }
            for source in sources
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def deserialize_sources(value: str) -> tuple[StoredSource, ...]:
    parsed = json.loads(value)
    if not isinstance(parsed, list):
        raise TypeError("会話履歴DBのsources形式が不正です")
    sources: list[StoredSource] = []
    for item in parsed:
        if not isinstance(item, dict):
            raise TypeError("会話履歴DBのsource形式が不正です")
        document_id, title = item.get("document_id"), item.get("title")
        publisher, source_url = item.get("publisher"), item.get("source_url")
        locator = item.get("locator")
        if not isinstance(document_id, str) or not document_id.startswith("doc_"):
            raise RuntimeError("会話履歴DBのdocument_id形式が不正です")
        if not isinstance(title, str) or not title:
            raise RuntimeError("会話履歴DBのtitle形式が不正です")
        if publisher is not None and not isinstance(publisher, str):
            raise RuntimeError("会話履歴DBのpublisher形式が不正です")
        if source_url is not None and not isinstance(source_url, str):
            raise RuntimeError("会話履歴DBのsource_url形式が不正です")
        if locator is not None and not isinstance(locator, str):
            raise RuntimeError("会話履歴DBのlocator形式が不正です")
        sources.append(
            StoredSource(
                document_id=document_id,
                title=title,
                publisher=publisher,
                source_url=source_url,
                locator=locator,
            )
        )
    return tuple(sources)


def conversation_title(question: str) -> str:
    return " ".join(question.split())[:MAX_TITLE_CHARS]


def require_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}には空でない文字列が必要です")
    return value.strip()


def optional_text(
    value: object, name: str, *, max_length: int | None = None
) -> str | None:
    if value is None:
        return None
    text = require_text(value, name)
    return text[:max_length] if max_length is not None else text


def safe_source_title(value: object) -> str:
    """Reject path-like source titles and enforce the display limit."""

    text = require_text(value, "source.title")
    if ABSOLUTE_PATH_IN_TEXT.search(text):
        raise ValueError("source.titleに絶対pathは使えません")
    return text[:MAX_SOURCE_TITLE_CHARS]


def safe_source_url(value: object) -> str | None:
    """Store only absolute HTTPS URLs for public sources."""

    text = optional_text(value, "source.source_url", max_length=2_000)
    if text is None:
        return None
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("source.source_urlにはHTTPS URLが必要です")
    return text


def safe_source_locator(value: object) -> str | None:
    """Keep short location labels and exclude path-like values from storage."""

    text = optional_text(value, "source.locator", max_length=MAX_SOURCE_LOCATOR_CHARS)
    if text is None:
        return None
    return None if ABSOLUTE_PATH_IN_TEXT.search(text) else text


def require_positive_integer(value: object, name: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name}には1以上の整数を指定してください")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def utc_now_text() -> str:
    return datetime_text(datetime.now(UTC))


def datetime_text(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def restrict_database_files(database_path: Path) -> None:
    for path in (
        database_path,
        Path(f"{database_path}-wal"),
        Path(f"{database_path}-shm"),
    ):
        if path.exists():
            chmod_best_effort(path, 0o600)


def chmod_best_effort(path: Path, mode: int) -> None:
    try:
        path.chmod(mode)
    except OSError:
        # Windows and some mounted filesystems do not support POSIX permission changes.
        pass
