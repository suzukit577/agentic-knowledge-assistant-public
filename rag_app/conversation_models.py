"""会話履歴の保存処理が受け渡すデータ構造を定義する"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class PublicSource(Protocol):
    """Application層の公開済みsourceに必要な属性"""

    document_id: str
    title: str
    publisher: str | None
    source_url: str | None
    locator: str | None


class AnswerForStorage(Protocol):
    """循環importを避けつつ、保存可能な回答を表す構造的な型"""

    request_id: str
    standalone_question: str
    snapshot_id: str
    answer: str
    outcome: str
    route: str
    verifier_status: str
    sources: Sequence[PublicSource]
    elapsed_ms: int


@dataclass(frozen=True)
class StoredSource:
    """履歴画面へ再掲できる公開済み文書参照"""

    document_id: str
    title: str
    publisher: str | None = None
    source_url: str | None = None
    locator: str | None = None


@dataclass(frozen=True)
class StoredTurn:
    """DBへ保存した1往復。raw traceやeventは含めない"""

    conversation_id: str
    turn_id: str
    request_id: str
    question: str
    standalone_question: str
    snapshot_id: str
    answer: str
    outcome: str
    route: str
    verifier_status: str
    # raw traceやtool eventは永続化せず、画面へ公開済みsourceだけを残す
    sources: tuple[StoredSource, ...]
    elapsed_ms: int
    created_at: str


@dataclass(frozen=True)
class ConversationSummary:
    """会話一覧に必要な最小情報"""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int
    snapshot_id: str


@dataclass(frozen=True)
class ConversationDetail:
    """会話の概要と保存済みturn"""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int
    snapshot_id: str
    turns: tuple[StoredTurn, ...]


class ConversationNotFoundError(LookupError):
    """追記対象の会話が存在しない場合に送出する"""
