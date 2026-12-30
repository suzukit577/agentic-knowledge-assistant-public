"""Attach verifiable coverage to listings that scanned the full snapshot."""


def complete_discovery_result(result: dict) -> dict:
    """Confirm an empty result only when the listing ran to completion."""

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
