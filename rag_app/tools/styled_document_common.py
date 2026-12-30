"""Share validation, path resolution and normalization for formatted documents."""

import re
import unicodedata

COLOR_FILTERS = (
    "any",
    "present",
    "none",
    "black",
    "white",
    "red",
    "yellow",
    "green",
    "blue",
    "magenta",
    "cyan",
    "gray",
)
MAX_RESULTS = 50
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Restrict color names to the approved set to avoid ambiguous format queries.


def _color_matches(actual: str | None, requested: str) -> bool:
    if requested not in COLOR_FILTERS:
        raise ValueError(f"未対応の色指定です: {requested}")
    if requested == "any":
        return True
    if requested == "present":
        return actual is not None
    if requested == "none":
        return actual is None
    if actual is None:
        return False
    normalized = actual.removeprefix("#").upper()
    named = {
        "black": {"black"},
        "white": {"white"},
        "red": {"red", "darkred"},
        "yellow": {"yellow"},
        "green": {"green", "darkgreen", "lightgreen"},
        "blue": {"blue", "darkblue", "lightblue"},
        "magenta": {"magenta"},
        "cyan": {"cyan"},
        "gray": {"gray", "grey"},
    }
    if normalized.casefold() in named[requested]:
        return True
    if not re.fullmatch(r"[0-9A-F]{6}", normalized):
        return False
    red, green, blue = (int(normalized[index : index + 2], 16) for index in (0, 2, 4))
    if requested == "black":
        return max(red, green, blue) < 70
    if requested == "white":
        return min(red, green, blue) > 220
    if requested == "red":
        return red > 120 and red > green * 1.4 and red > blue * 1.4
    if requested == "yellow":
        return red > 140 and green > 120 and blue < min(red, green) * 0.7
    if requested == "green":
        return green > 90 and green > red * 1.2 and green > blue * 1.15
    if requested == "blue":
        return blue > 100 and blue > red * 1.2 and blue > green * 1.15
    if requested == "magenta":
        return red > 120 and blue > 100 and green < min(red, blue) * 0.75
    if requested == "cyan":
        return green > 100 and blue > 100 and red < min(green, blue) * 0.75
    return max(red, green, blue) - min(red, green, blue) < 25


def _state_matches(actual, requested: str) -> bool:
    if requested == "any":
        return True
    if requested == "true":
        return actual not in (None, False)
    if requested == "false":
        return actual in (None, False)
    raise ValueError(f"未対応の書式指定です: {requested}")


def _query_terms(query: str) -> list[str]:
    terms = [
        _normalize(term).casefold()
        for term in re.split(r"[\s、,;/／]+", query)
        if len(_normalize(term).strip()) >= 2
    ]
    return list(dict.fromkeys(terms))


def _element_text(element) -> str:
    return "".join(text.text or "" for text in element.iter(W + "t"))


def _validate_limit(limit: int) -> None:
    if not 1 <= limit <= MAX_RESULTS:
        raise ValueError(f"limitは1から{MAX_RESULTS}の範囲で指定してください")


def _tool_result(operation) -> dict:
    try:
        return operation()
    # Normalize format-specific parser and library exceptions at the tool boundary.
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "error": str(error)}


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value)
