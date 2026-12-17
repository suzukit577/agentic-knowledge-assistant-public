"""Snapshot全体を走査した資料列挙結果へ、検証可能な網羅性を付与する"""


def complete_discovery_result(result: dict) -> dict:
    """0件が上限打切りでない場合だけ、決定的な不存在回答を付ける"""

    matched_count = result.get("matched_count")
    truncated = result.get("truncated")
    if not isinstance(matched_count, int) or not isinstance(truncated, bool):
        raise TypeError("discovery result requires matched_count and truncated")
    completed = dict(result)
    completed["coverage_complete"] = not truncated
    if matched_count == 0 and not truncated:
        completed.update(
            answer="該当なし",
            answer_is_deterministic=True,
        )
    return completed


__all__ = ["complete_discovery_result"]
