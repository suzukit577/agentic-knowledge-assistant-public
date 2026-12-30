"""Extract numeric facts across documents and compute differences between values selected by ID."""

import json
from decimal import ROUND_HALF_UP, Decimal

from rag_app.tools.multi_document_helpers import (
    NUMBER_PATTERN,
    _json_segments,
    _normalize,
    _visible_fact,
)
from rag_app.tools.multi_document_models import MultiDocumentRecord, NumericFact

STYLED_EXTENSIONS = {".docx", ".pdf", ".pptx"}
TEXT_EXTENSIONS = {".md", ".py", ".txt", ".yaml", ".yml"}
MAX_FACT_FILES = 20
MAX_FACT_RESULTS = 30


class MultiDocumentFactsMixin:
    """Allow subsequent calculations to use only fact IDs issued by a search."""

    def search_numeric_facts(
        self,
        document_ids: list[str],
        query_terms: list[str],
        limit: int,
    ) -> dict:
        if not 1 <= len(document_ids) <= MAX_FACT_FILES:
            raise ValueError(
                f"document_idsは1件から{MAX_FACT_FILES}件の範囲で指定してください"
            )
        if not query_terms or any(not term.strip() for term in query_terms):
            raise ValueError("query_termsを1件以上指定してください")
        if not 1 <= limit <= MAX_FACT_RESULTS:
            raise ValueError(f"limitは1から{MAX_FACT_RESULTS}の範囲で指定してください")
        terms = [_normalize(term).casefold() for term in query_terms]
        results = []
        for record in self._records(document_ids):
            for locator, content in self._segments(record):
                matched = [
                    term for term in terms if term in _normalize(content).casefold()
                ]
                if not matched:
                    continue
                numeric_facts = self._register_facts(record, locator, content)
                if numeric_facts:
                    results.append(
                        {
                            "document_id": record.document_id,
                            "title": record.title,
                            "locator": locator,
                            "content": content[:1_500],
                            "matched_terms": matched,
                            "numeric_facts": numeric_facts,
                        }
                    )
        if not results:
            raise ValueError("検索語に一致する数値factがありません")
        if len(results) > limit:
            raise ValueError("数値factの一致segmentがlimitを超えています")
        return {
            "ok": True,
            "result_count": len(results),
            "results": results,
            "truncated": False,
        }

    def _register_facts(
        self, record: MultiDocumentRecord, locator: str, content: str
    ) -> list[dict]:
        visible = []
        for number in NUMBER_PATTERN.findall(_normalize(content)):
            value = Decimal(number.replace(",", ""))
            fact_id = f"fact_{len(self.facts) + 1:03d}"
            fact = NumericFact(
                fact_id=fact_id,
                document_id=record.document_id,
                title=record.title,
                value=value,
                locator=locator,
                content=content[:1_500],
            )
            self.facts[fact_id] = fact
            visible.append({"fact_id": fact_id, "value": format(value, "f")})
        return visible

    def calculate_difference(
        self,
        minuend_fact_id: str,
        subtrahend_fact_id: str,
        decimal_places: int,
        absolute: bool,
    ) -> dict:
        if not 0 <= decimal_places <= 12:
            raise ValueError("decimal_placesは0から12の範囲で指定してください")
        minuend = self._fact(minuend_fact_id)
        subtrahend = self._fact(subtrahend_fact_id)
        difference = minuend.value - subtrahend.value
        if absolute:
            difference = abs(difference)
        quantum = Decimal(1).scaleb(-decimal_places)
        rounded = difference.quantize(quantum, rounding=ROUND_HALF_UP)
        return {
            "ok": True,
            "operation": "absolute_difference" if absolute else "difference",
            "minuend": _visible_fact(minuend),
            "subtrahend": _visible_fact(subtrahend),
            "raw_result": format(difference, "f"),
            "decimal_places": decimal_places,
            "result": f"{rounded:.{decimal_places}f}",
            "answer": f"{rounded:.{decimal_places}f}",
            "answer_is_deterministic": True,
        }

    def _segments(self, record: MultiDocumentRecord) -> list[tuple[str, str]]:
        if record.extension in STYLED_EXTENSIONS:
            return self.styled_toolkit.text_segments(record.document_id)
        if record.extension == ".json":
            try:
                value = json.loads(record.path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError("JSONを読み込めませんでした") from error
            return list(_json_segments(value))
        if record.extension in TEXT_EXTENSIONS:
            return [
                (f"line_{number:04d}", line)
                for number, line in enumerate(
                    record.path.read_text(encoding="utf-8").splitlines(), start=1
                )
                if line.strip()
            ]
        raise ValueError("本文fact抽出に未対応の形式です")
