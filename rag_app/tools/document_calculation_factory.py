"""Expose document arithmetic as LangChain tools with fixed inputs."""

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.document_calculation_helpers import _tool_result
from rag_app.tools.document_calculation_models import (
    CalculateDocumentValuesInput,
    CalculationStep,
    EmptyInput,
    ListCalculationDocumentsInput,
    SearchDocumentFactsInput,
)

# Separate framework integration so arithmetic rules can be tested without LangChain.


def create_document_calculation_tools(
    toolkit,
) -> list[BaseTool]:
    """Return strict-mode tools restricted to document facts from the snapshot."""

    def inspect_question_values() -> dict:
        """Return value IDs for ratios and percentages stated in the question."""

        return _tool_result(toolkit.inspect_question_values)

    def list_calculation_documents(
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """List potential calculation sources and return opaque document IDs."""

        return _tool_result(
            lambda: toolkit.list_documents(
                name_contains,
                extensions,
                collection,
                role,
                limit,
            )
        )

    def search_document_numeric_facts(
        document_id: str,
        query_terms: list[str],
        limit: int,
    ) -> dict:
        """Return labeled numeric facts with locators and value IDs for the selected document."""

        return _tool_result(
            lambda: toolkit.search_numeric_facts(
                document_id,
                query_terms,
                limit,
            )
        )

    def calculate_document_values(
        steps: list[CalculationStep],
        decimal_places: int,
    ) -> dict:
        """Use only retrieved value IDs for basic arithmetic, absolute differences and final rounding."""

        return _tool_result(lambda: toolkit.calculate(steps, decimal_places))

    return [
        StructuredTool.from_function(
            func=inspect_question_values,
            name="inspect_question_values",
            description=(
                "質問に明示された「4分の3」、分数、割合、倍数を安全な"
                "dimensionless value IDへ変換する。"
            ),
            args_schema=EmptyInput,
        ),
        StructuredTool.from_function(
            func=list_calculation_documents,
            name="list_calculation_documents",
            description=(
                "単一文書計算の最初に使用する。DOCX・PPTX・PDFを"
                "title・collection・role・形式で列挙する。"
            ),
            args_schema=ListCalculationDocumentsInput,
        ),
        StructuredTool.from_function(
            func=search_document_numeric_facts,
            name="search_document_numeric_facts",
            description=(
                "選択した1文書からlabelに一致する数値をsource・locator・"
                "unit・税込区分・value ID付きで返す。"
            ),
            args_schema=SearchDocumentFactsInput,
        ),
        StructuredTool.from_function(
            func=calculate_document_values,
            name="calculate_document_values",
            description=(
                "取得済みvalue IDと先行stepだけを使い、最大8 stepの四則演算・"
                "絶対差をDecimalで計算し、最後だけ指定桁へ丸める。"
            ),
            args_schema=CalculateDocumentValuesInput,
        ),
    ]
