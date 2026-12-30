"""Remove local details from tool failures before returning them to the provider."""

import re

_TOOL_ERROR_KEYS = {"error", "errors", "exception", "traceback"}


def redact_tool_error_details(
    value: object,
    *,
    inside_skipped: bool = False,
    root: bool = True,
) -> object:
    """Keep evidence values and replace only exception text and skip reasons with fixed messages."""

    if isinstance(value, dict):
        sanitized = {}
        for key, item in value.items():
            normalized_key = str(key).casefold()
            if (
                (root or inside_skipped)
                and normalized_key in _TOOL_ERROR_KEYS
                or inside_skipped
                and normalized_key == "reason"
            ):
                sanitized[key] = _safe_error_text(item)
            else:
                sanitized[key] = redact_tool_error_details(
                    item,
                    inside_skipped=(inside_skipped or normalized_key == "skipped"),
                    root=False,
                )
        return sanitized
    if isinstance(value, list):
        return [
            redact_tool_error_details(item, inside_skipped=inside_skipped, root=False)
            for item in value
        ]
    if isinstance(value, tuple):
        return tuple(
            redact_tool_error_details(item, inside_skipped=inside_skipped, root=False)
            for item in value
        )
    return value


def _safe_error_text(value: object) -> str:
    """Keep actionable validation messages and redact likely paths and credentials."""

    if not isinstance(value, str):
        return "[redacted-tool-error]"
    redacted = re.sub(
        r"(?<!\w)/(?:[^/\s]+/)+[^/\s]+",
        "<local-path>",
        value,
    )
    redacted = re.sub(
        r"[A-Za-z]:\\(?:[^\\\s]+\\)*[^\\\s]+",
        "<local-path>",
        redacted,
    )
    redacted = re.sub(r"\bsk-[A-Za-z0-9_-]{8,}\b", "<credential>", redacted)
    redacted = re.sub(
        r"(?i)\b(api[_-]?key|password|token)\s*[:=]\s*\S+",
        r"\1=<credential>",
        redacted,
    )
    return " ".join(redacted.split())[:500] or "[redacted-tool-error]"
