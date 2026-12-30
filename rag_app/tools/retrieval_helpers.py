"""Locate search hits by line and construct safe error responses."""

from pathlib import Path

PLAIN_TEXT_EXTENSIONS = {".json", ".md", ".py", ".txt", ".yaml", ".yml"}


def find_line_range(path: Path, content: str) -> tuple[int, int] | None:
    """Find a retrieved chunk in the original text and return its one-based line range."""

    if path.suffix.lower() not in PLAIN_TEXT_EXTENSIONS:
        return None
    text = path.read_text(encoding="utf-8")
    needle = content.strip()
    position = text.find(needle)
    if position < 0:
        first_line = next(
            (line.strip() for line in needle.splitlines() if line.strip()), ""
        )
        position = text.find(first_line) if first_line else -1
    if position < 0:
        return None
    start_line = text.count("\n", 0, position) + 1
    return start_line, start_line + max(needle.count("\n"), 0)


def tool_result(operation) -> dict:
    """Convert expected input and read errors into results the model can act on."""

    try:
        return operation()
    except (KeyError, OSError, TypeError, UnicodeError, ValueError) as error:
        # The runtime redacts errors before provider calls. Represent failures here
        # as dictionaries so the tool loop can correct its arguments.
        return {"ok": False, "error": str(error)}
