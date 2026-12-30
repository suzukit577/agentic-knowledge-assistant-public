"""Select from the fixed document list and extract numbers with source locations."""

from decimal import Decimal

from rag_app.tools.document_calculation_helpers import (
    NUMBER_PATTERN,
    _fact_label,
    _infer_tax_basis,
    _infer_unit,
    _normalize,
    _number_context,
    _visible_value,
)
from rag_app.tools.document_calculation_models import CalculationValue
from rag_app.tools.styled_document import StyledDocumentToolkit
from rag_app.workspace_models import DocumentWorkspaceSnapshot

MAX_FACT_RESULTS = 20


class DocumentFactMixin:
    """Register facts from a single document selected by opaque ID."""

    def __init__(self, snapshot: DocumentWorkspaceSnapshot, question: str) -> None:
        self.question = question
        self.documents = StyledDocumentToolkit(snapshot)
        self.records_by_id = {
            record.file_id: record for record in self.documents.records
        }
        # Calculate by issued value IDs so the agent cannot supply arbitrary numbers.
        self.values: dict[str, CalculationValue] = {}
        self.question_value_ids = self._register_question_values()

    def list_documents(
        self,
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """Narrow potential calculation sources using public metadata only."""

        return self.documents.list_documents(
            name_contains,
            extensions,
            collection,
            role,
            limit,
        )

    def search_numeric_facts(
        self,
        document_id: str,
        query_terms: list[str],
        limit: int,
    ) -> dict:
        """Register facts with units from matching segments in the selected document."""

        record = self.records_by_id.get(document_id)
        if record is None:
            raise ValueError("未知のdocument IDです")
        if not 1 <= len(query_terms) <= 5 or any(
            not term.strip() for term in query_terms
        ):
            raise ValueError("query_termsは空でない1件から5件を指定してください")
        if not 1 <= limit <= MAX_FACT_RESULTS:
            raise ValueError(f"limitは1から{MAX_FACT_RESULTS}の範囲で指定してください")

        terms = [_normalize(term).casefold() for term in query_terms]
        facts = []
        for locator, content in self.documents.text_segments(document_id):
            normalized = _normalize(content)
            matched_terms = [term for term in terms if term in normalized.casefold()]
            if not matched_terms:
                continue
            for match in NUMBER_PATTERN.finditer(normalized):
                value_id = f"fact_{sum(key.startswith('fact_') for key in self.values) + 1:03d}"
                context = _number_context(normalized, match.start(), match.end())
                value = CalculationValue(
                    value_id=value_id,
                    value=Decimal(match.group().replace(",", "")),
                    unit=_infer_unit(context),
                    tax_basis=_infer_tax_basis(context),
                    document_id=document_id,
                    title=record.title,
                    locator=locator,
                    label=_fact_label(context, match.group()),
                    content=content[:1_500],
                    source_ids=(value_id,),
                )
                self.values[value_id] = value
                facts.append({**_visible_value(value), "matched_terms": matched_terms})
        if not facts:
            raise ValueError("検索語に一致する数値factがありません")
        if len(facts) > limit:
            raise ValueError("数値factがlimitを超えました")
        return {
            "ok": True,
            "document_id": document_id,
            "title": record.title,
            "result_count": len(facts),
            "facts": facts,
            "truncated": False,
        }
