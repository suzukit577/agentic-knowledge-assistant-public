"""Expose document comparisons through LangChain tools with fixed inputs."""

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.multi_document_helpers import _tool_result
from rag_app.tools.multi_document_models import (
    CalculateDifferenceInput,
    CompareDocumentsInput,
    ListMultiDocumentsInput,
    SearchFactsInput,
)


def create_multi_document_tools(toolkit) -> list[BaseTool]:
    """Return tools accepting only opaque IDs from the snapshot."""

    def list_multi_documents(
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        return _tool_result(
            lambda: toolkit.list_documents(
                name_contains, extensions, collection, role, limit
            )
        )

    def compare_documents(
        first_document_id: str,
        second_document_id: str,
        limit: int,
    ) -> dict:
        return _tool_result(
            lambda: toolkit.compare_documents(
                first_document_id, second_document_id, limit
            )
        )

    def search_multi_document_facts(
        document_ids: list[str],
        query_terms: list[str],
        limit: int,
    ) -> dict:
        return _tool_result(
            lambda: toolkit.search_numeric_facts(document_ids, query_terms, limit)
        )

    def calculate_fact_difference(
        minuend_fact_id: str,
        subtrahend_fact_id: str,
        decimal_places: int,
        absolute: bool,
    ) -> dict:
        return _tool_result(
            lambda: toolkit.calculate_difference(
                minuend_fact_id,
                subtrahend_fact_id,
                decimal_places,
                absolute,
            )
        )

    definitions = (
        (
            list_multi_documents,
            "list_multi_documents",
            "複数資料調査の最初に使用し、公開metadataとdocument IDを返す。",
            ListMultiDocumentsInput,
        ),
        (
            compare_documents,
            "compare_documents",
            "同じ形式の2文書の本文をlocator単位で比較する。",
            CompareDocumentsInput,
        ),
        (
            search_multi_document_facts,
            "search_multi_document_facts",
            "選択文書からlabelに一致する数値をfact ID付きで返す。",
            SearchFactsInput,
        ),
        (
            calculate_fact_difference,
            "calculate_fact_difference",
            "発行済みの2つのfact IDだけを使い差または絶対差を計算する。",
            CalculateDifferenceInput,
        ),
    )
    return [
        StructuredTool.from_function(
            func=func, name=name, description=description, args_schema=schema
        )
        for func, name, description, schema in definitions
    ]
