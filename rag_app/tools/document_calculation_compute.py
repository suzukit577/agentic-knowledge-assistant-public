"""Compute a deterministic result from extracted values alone."""

from decimal import ROUND_HALF_UP, Decimal

from rag_app.tools.document_calculation_helpers import (
    FRACTION_PATTERN,
    MULTIPLE_PATTERN,
    PERCENT_PATTERN,
    SLASH_FRACTION_PATTERN,
    _calculate_step,
    _format_answer,
    _fraction_value,
    _normalize,
    _require_value,
    _visible_value,
)
from rag_app.tools.document_calculation_models import CalculationStep, CalculationValue

MAX_CALCULATION_STEPS = 8


class DocumentValueCalculationMixin:
    """Accept only values registered from the question or document."""

    def inspect_question_values(self) -> dict:
        if not self.question_value_ids:
            raise ValueError("質問から安全に利用できる比率・割合を取得できません")
        return {
            "ok": True,
            "value_count": len(self.question_value_ids),
            "values": [
                _visible_value(self.values[value_id])
                for value_id in self.question_value_ids
            ],
        }

    def calculate(
        self,
        steps: list[CalculationStep],
        decimal_places: int,
    ) -> dict:
        if not 1 <= len(steps) <= MAX_CALCULATION_STEPS:
            raise ValueError(
                f"stepsは1件から{MAX_CALCULATION_STEPS}件の範囲で指定してください"
            )
        if not 0 <= decimal_places <= 12:
            raise ValueError("decimal_placesは0から12の範囲で指定してください")

        # Store intermediate results separately to keep the original fact registry unchanged.
        working = dict(self.values)
        visible_steps = []
        for index, step in enumerate(steps, start=1):
            left = _require_value(working, step.left_id)
            right = _require_value(working, step.right_id)
            result_value, unit, tax_basis = _calculate_step(
                step.operation,
                left,
                right,
            )
            result_id = f"step_{index}"
            source_ids = tuple(dict.fromkeys((*left.source_ids, *right.source_ids)))
            result = CalculationValue(
                value_id=result_id,
                value=result_value,
                unit=unit,
                tax_basis=tax_basis,
                document_id=None,
                title="calculation",
                locator=result_id,
                label=step.operation,
                content="",
                source_ids=source_ids,
            )
            working[result_id] = result
            visible_steps.append(
                {
                    "result_id": result_id,
                    "operation": step.operation,
                    "left_id": step.left_id,
                    "right_id": step.right_id,
                    "raw_result": format(result_value, "f"),
                    "unit": unit,
                    "tax_basis": tax_basis,
                }
            )

        final = working[f"step_{len(steps)}"]
        sources = [_visible_value(working[source_id]) for source_id in final.source_ids]
        if not any(source["document_id"] is not None for source in sources):
            raise ValueError("文書由来の数値factが計算に使われていません")
        quantum = Decimal(1).scaleb(-decimal_places)
        rounded = final.value.quantize(quantum, rounding=ROUND_HALF_UP)
        answer = _format_answer(rounded, decimal_places, final.unit)
        return {
            "ok": True,
            "operation": "document_calculation",
            "step_count": len(visible_steps),
            "steps": visible_steps,
            "sources": sources,
            "raw_result": format(final.value, "f"),
            "result": format(rounded, f".{decimal_places}f"),
            "decimal_places": decimal_places,
            "unit": final.unit,
            "tax_basis": final.tax_basis,
            "answer": answer,
            "answer_is_deterministic": True,
        }

    def _register_question_values(self) -> tuple[str, ...]:
        candidates = []
        for pattern, converter, kind in (
            (
                FRACTION_PATTERN,
                _fraction_value,
                "fraction",
            ),
            (
                SLASH_FRACTION_PATTERN,
                _fraction_value,
                "fraction",
            ),
            (
                PERCENT_PATTERN,
                lambda match: Decimal(match.group("value")) / Decimal(100),
                "percent",
            ),
            (
                MULTIPLE_PATTERN,
                lambda match: Decimal(match.group("value")),
                "multiple",
            ),
        ):
            for match in pattern.finditer(_normalize(self.question)):
                candidates.append(
                    (match.start(), match.group(), converter(match), kind)
                )

        value_ids = []
        occupied_spans = set()
        for start, raw, value, kind in sorted(candidates):
            span = (start, start + len(raw))
            if span in occupied_spans:
                continue
            occupied_spans.add(span)
            value_id = f"question_{len(value_ids) + 1:03d}"
            self.values[value_id] = CalculationValue(
                value_id=value_id,
                value=value,
                unit="dimensionless",
                tax_basis=None,
                document_id=None,
                title="question",
                locator=f"question/{kind}_{len(value_ids) + 1:03d}",
                label=raw,
                content=raw,
                source_ids=(value_id,),
            )
            value_ids.append(value_id)
        return tuple(value_ids)
