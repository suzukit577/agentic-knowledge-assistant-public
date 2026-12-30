"""Validate units, perform arithmetic and format document values."""

import re
import unicodedata
from decimal import Decimal

from rag_app.tools.document_calculation_models import CalculationValue

NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9_.])-?\d[\d,]*(?:\.\d+)?")
FRACTION_PATTERN = re.compile(
    r"(?P<denominator>\d+(?:\.\d+)?)分の(?P<numerator>\d+(?:\.\d+)?)"
)
SLASH_FRACTION_PATTERN = re.compile(
    r"(?P<numerator>\d+(?:\.\d+)?)\s*/\s*(?P<denominator>\d+(?:\.\d+)?)"
)
PERCENT_PATTERN = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*(?:%|％)")
MULTIPLE_PATTERN = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*倍")
CLAUSE_BOUNDARIES = "、。\n；;"

# Require compatible units and tax treatment to prevent plausible but incorrect results.


def _calculate_step(
    operation: str,
    left: CalculationValue,
    right: CalculationValue,
) -> tuple[Decimal, str, str | None]:
    if operation in {"add", "subtract", "absolute_difference"}:
        if left.unit != right.unit or left.tax_basis != right.tax_basis:
            raise ValueError("加減算にはunitと税込区分が同じvalueを指定してください")
        result = left.value - right.value
        if operation == "add":
            result = left.value + right.value
        elif operation == "absolute_difference":
            result = abs(result)
        return result, left.unit, left.tax_basis
    if operation == "multiply":
        unit, tax_basis = _multiply_unit(left, right)
        return left.value * right.value, unit, tax_basis
    if operation == "divide":
        if right.value == 0:
            raise ValueError("0で除算できません")
        unit, tax_basis = _divide_unit(left, right)
        return left.value / right.value, unit, tax_basis
    raise ValueError(f"未対応のoperationです: {operation}")


def _fraction_value(match: re.Match) -> Decimal:
    denominator = Decimal(match.group("denominator"))
    if denominator == 0:
        raise ValueError("質問内の比率を0で除算できません")
    return Decimal(match.group("numerator")) / denominator


def _multiply_unit(
    left: CalculationValue,
    right: CalculationValue,
) -> tuple[str, str | None]:
    if left.unit == "dimensionless":
        return right.unit, right.tax_basis
    if right.unit == "dimensionless":
        return left.unit, left.tax_basis
    if {left.unit, right.unit} == {"hours", "JPY_per_hour"}:
        rate = left if left.unit == "JPY_per_hour" else right
        return "JPY", rate.tax_basis
    raise ValueError("このunit同士の乗算には対応していません")


def _divide_unit(
    left: CalculationValue,
    right: CalculationValue,
) -> tuple[str, str | None]:
    if left.unit == right.unit:
        return "dimensionless", None
    if right.unit == "dimensionless":
        return left.unit, left.tax_basis
    if left.unit == "JPY" and right.unit == "hours":
        return "JPY_per_hour", left.tax_basis
    if left.unit == "JPY" and right.unit == "JPY_per_hour":
        return "hours", None
    raise ValueError("このunit同士の除算には対応していません")


def _require_value(
    values: dict[str, CalculationValue],
    value_id: str,
) -> CalculationValue:
    value = values.get(value_id)
    if value is None:
        raise ValueError(f"未知または未計算のvalue IDです: {value_id}")
    return value


def _visible_value(value: CalculationValue) -> dict:
    return {
        "value_id": value.value_id,
        "value": format(value.value, "f"),
        "unit": value.unit,
        "tax_basis": value.tax_basis,
        "document_id": value.document_id,
        "title": value.title,
        "locator": value.locator,
        "label": value.label,
        "content": value.content,
    }


def _number_context(text: str, start: int, end: int) -> str:
    left = max((text.rfind(mark, 0, start) for mark in CLAUSE_BOUNDARIES), default=-1)
    right_candidates = [
        position
        for mark in CLAUSE_BOUNDARIES
        if (position := text.find(mark, end)) >= 0
    ]
    right = min(right_candidates) if right_candidates else len(text)
    return text[left + 1 : right].strip()


def _fact_label(context: str, number: str) -> str:
    return context.replace(number, "{value}", 1).strip()


def _infer_unit(context: str) -> str:
    normalized = _normalize(context).casefold()
    if "時間単価" in normalized or "円/時間" in normalized:
        return "JPY_per_hour"
    if "時間" in normalized or "工数" in normalized:
        return "hours"
    if "円" in normalized or "jpy" in normalized:
        return "JPY"
    return "dimensionless"


def _infer_tax_basis(context: str) -> str | None:
    normalized = _normalize(context)
    if "税込" in normalized:
        return "tax_included"
    if "税抜" in normalized or "消費税別" in normalized:
        return "tax_excluded"
    if "消費税" in normalized:
        return "tax_amount"
    return None


def _format_answer(value: Decimal, decimal_places: int, unit: str) -> str:
    number = f"{value:,.{decimal_places}f}"
    return {
        "JPY": f"{number}円",
        "hours": f"{number}時間",
        "JPY_per_hour": f"{number}円/時間",
    }.get(unit, number)


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value)


def _tool_result(operation) -> dict:
    try:
        return operation()
    except (ArithmeticError, KeyError, TypeError, ValueError) as error:
        # Keep parser exceptions containing local paths out of model requests.
        return {
            "ok": False,
            "error": "tool execution failed",
            "error_type": type(error).__name__,
        }
