"""複数文書ツールで共有する正規化、表示、安全な実行を補助する"""

import re
import unicodedata

from rag_app.tools.multi_document_models import NumericFact

NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9_.])-?\d[\d,]*(?:\.\d+)?")


def _json_segments(value, path: str = "$"):
    """JSON scalarを安定したlocator付きsegmentに変換する"""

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
    """Pathを含まないfact projectionを返す"""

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
    """変更segmentの直前にある同一containerの不変labelを返す"""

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
        # parserの例外文にlocal pathが含まれてもproviderへ送らない
        return {
            "ok": False,
            "error": "tool execution failed",
            "error_type": type(error).__name__,
        }


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value)
