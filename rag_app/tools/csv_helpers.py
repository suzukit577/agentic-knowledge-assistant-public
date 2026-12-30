"""Round CSV results, convert them to JSON and construct deterministic answers."""

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

# Convert pandas and NumPy values to JSON primitives before sending them to the provider.


def _tool_result(operation) -> dict:
    try:
        return operation()
    except (KeyError, TypeError, ValueError) as error:
        return {"ok": False, "error": str(error)}


def _rounded_value(value: object, digits: int) -> object:
    if digits < 0 or pd.isna(value):
        return _json_value(value)
    quantizer = Decimal(1).scaleb(-digits)
    rounded = Decimal(str(value)).quantize(quantizer, rounding=ROUND_HALF_UP)
    return int(rounded) if digits == 0 else float(rounded)


def _deterministic_group_answer(
    matches: list[dict],
    group_by: list[str],
) -> str | None:
    if len(matches) != 1:
        return None
    group = matches[0].get("group")
    if not isinstance(group, dict) or any(
        group.get(column) is None for column in group_by
    ):
        return None
    if len(group_by) == 1:
        return str(group[group_by[0]])
    return "、".join(f"{column}={group[column]}" for column in group_by)


def _json_value(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value
