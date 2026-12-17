"""検索結果の行位置と、安全な失敗応答の組み立てを補助する"""

from pathlib import Path

PLAIN_TEXT_EXTENSIONS = {".json", ".md", ".py", ".txt", ".yaml", ".yml"}


def find_line_range(path: Path, content: str) -> tuple[int, int] | None:
    """検索chunkを原文内で再探索し、1始まりの行範囲を返す"""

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
    """想定内の入力・読込失敗をLLMが修正できる結果へ変換する"""

    try:
        return operation()
    except (KeyError, OSError, TypeError, UnicodeError, ValueError) as error:
        # Runtimeがprovider送信前にerror本文をredactする。ここではtool loopが
        # 引数を修正できるよう失敗をdictへ固定する
        return {"ok": False, "error": str(error)}
