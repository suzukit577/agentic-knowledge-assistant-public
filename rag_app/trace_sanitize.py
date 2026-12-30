"""Remove secrets, text and absolute paths from trace values."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

_SENSITIVE_KEY_PARTS = ("api_key", "password", "data_url", "image_url")
_OMITTED_VALUE_KEYS = {
    "content",
    "error",
    "page_content",
    "rows",
    "raw_rows",
    "image",
    "images",
    "chunks",
}


def make_record(question_index: object, event: str, payload: dict) -> dict:
    """Create a sanitized record shared by file and memory traces."""

    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "question_index": sanitize(question_index),
        "event": event,
        **sanitize(payload),
    }


def sanitize(value):
    """Redact potentially sensitive values before applying the recursive allowlist."""

    if isinstance(value, dict):
        sanitized = {}
        for key, item in value.items():
            key_text = str(key)
            normalized_key = key_text.casefold()
            should_redact = normalized_key in _OMITTED_VALUE_KEYS or any(
                part in normalized_key for part in _SENSITIVE_KEY_PARTS
            )
            sanitized[key_text] = "[redacted]" if should_redact else sanitize(item)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [sanitize(item) for item in value]
    if isinstance(value, Path):
        return value.name
    if isinstance(value, str):
        if value.startswith("data:image/"):
            return "[redacted-image-data]"
        sanitized = value
        # Omit runtime roots from traces to keep local directory layouts out of shared logs.
        for root in (str(Path.cwd()), str(Path.home())):
            if root:
                sanitized = sanitized.replace(root, "[redacted-path]")
        return sanitized
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)
