"""Define the data structures exchanged by conversation storage."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class PublicSource(Protocol):
    """Attributes required for public sources from the application layer."""

    document_id: str
    title: str
    publisher: str | None
    source_url: str | None
    locator: str | None


class AnswerForStorage(Protocol):
    """Describe a storable answer structurally to avoid circular imports."""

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
    """Public document reference that can be shown in history."""

    document_id: str
    title: str
    publisher: str | None = None
    source_url: str | None = None
    locator: str | None = None


@dataclass(frozen=True)
class StoredTurn:
    """One stored exchange without raw traces or events."""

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
    # Store only sources already visible in the UI and discard raw traces and tool events.
    sources: tuple[StoredSource, ...]
    elapsed_ms: int
    created_at: str


@dataclass(frozen=True)
class ConversationSummary:
    """Minimal conversation details for the history list."""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int
    snapshot_id: str


@dataclass(frozen=True)
class ConversationDetail:
    """Conversation summary and saved turns."""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    turn_count: int
    snapshot_id: str
    turns: tuple[StoredTurn, ...]


class ConversationNotFoundError(LookupError):
    """The conversation selected for appending no longer exists."""
