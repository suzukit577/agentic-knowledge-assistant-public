"""Share normalization, display and safe execution helpers across multi-document tools."""

import re
import unicodedata

from rag_app.tools.multi_document_models import NumericFact

NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9_.])-?\d[\d,]*(?:\.\d+)?")


def _json_segments(value, path: str = "$"):
    """Convert a JSON scalar into a segment with a stable locator."""

    if isinstance(value, dict):
        for key, child in value.items():
            yield from _json_segments(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _json_segments(child, f"{path}[{index}]")
    else:
        key = path.rsplit(".", 1)[-1]
        yield path, f"{key}: {value}"


def _visible_fact(fact: NumericFact) -> dict:
    """Return a view of the fact without its path."""

    return {
        "fact_id": fact.fact_id,
        "value": format(fact.value, "f"),
        "document_id": fact.document_id,
        "title": fact.title,
        "locator": fact.locator,
        "content": fact.content,
    }


def _normalized_text(value: str | None) -> str | None:
    if value is None:
        return None
    return " ".join(_normalize(value).split())


def _previous_unchanged_label(
    locator: str,
    first_segments: dict[str, str],
    second_segments: dict[str, str],
) -> str | None:
    """Return the preceding unchanged label in the changed segment's container."""

    parent = locator.rsplit("/", 1)[0]
    preceding = [
        candidate
        for candidate in first_segments
        if candidate.rsplit("/", 1)[0] == parent
        and candidate < locator
        and _normalized_text(first_segments[candidate])
        == _normalized_text(second_segments.get(candidate))
    ]
    if not preceding:
        return None
    label = first_segments[max(preceding)].strip()
    return label if label and len(label) <= 50 else None


def _tool_result(operation) -> dict:
    try:
        return operation()
    except Exception as error:  # noqa: BLE001
        # Keep local paths in parser exceptions out of provider requests.
        return {
            "ok": False,
            "error": "tool execution failed",
            "error_type": type(error).__name__,
        }


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value)
