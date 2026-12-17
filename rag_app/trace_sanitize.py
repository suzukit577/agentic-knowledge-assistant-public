"""Traceへ保存する値から秘密情報・本文・絶対pathを除去する"""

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
    """file traceとmemory traceで共通の安全なrecordを生成する"""

    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "question_index": sanitize(question_index),
        "event": event,
        **sanitize(payload),
    }


def sanitize(value):
    """再帰的なallowlist変換前に、機密になり得る値を伏せる"""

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
        # 実行環境のrootをtraceへ残さず、共有されたログから端末構成を隠す
        for root in (str(Path.cwd()), str(Path.home())):
            if root:
                sanitized = sanitized.replace(root, "[redacted-path]")
        return sanitized
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)
