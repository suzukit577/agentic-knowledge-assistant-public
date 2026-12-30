"""Expose registered document search through LangChain tools with fixed inputs."""

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.retrieval_helpers import tool_result
from rag_app.tools.retrieval_models import (
    DiscoverDocumentsInput,
    ListDocumentsInput,
    ReadDocumentSectionInput,
    SearchDocumentsInput,
)


def create_retrieval_tools(toolkit) -> list[BaseTool]:
    """Return read-only search tools without path arguments."""

    def discover_workspace_documents(query: str, limit: int) -> dict:
        """Find relevant chunks across the workspace without requiring document names."""

        return tool_result(lambda: toolkit.discover_documents(query, limit))

    def list_workspace_documents(
        name_contains: str,
        extensions: list[str],
        collection: str,
        role: str,
        limit: int,
    ) -> dict:
        """List searchable documents by public metadata."""

        return tool_result(
            lambda: toolkit.list_documents(
                name_contains,
                extensions,
                collection,
                role,
                limit,
            )
        )

    def search_workspace_documents(
        query: str,
        document_ids: list[str],
        limit: int,
    ) -> dict:
        """Restrict semantic search to IDs returned by tools."""

        return tool_result(lambda: toolkit.search_documents(query, document_ids, limit))

    def read_document_section(
        document_id: str,
        start_line: int,
        end_line: int,
    ) -> dict:
        """Fetch additional lines from a specified plain-text range."""

        return tool_result(
            lambda: toolkit.read_document_section(document_id, start_line, end_line)
        )

    return [
        StructuredTool.from_function(
            func=discover_workspace_documents,
            name="discover_workspace_documents",
            description=(
                "内容について質問されたとき最初に使う。資料名やIDを指定せず、"
                "workspace全体から意味的に近い記載とdocument IDを返す。"
            ),
            args_schema=DiscoverDocumentsInput,
        ),
        StructuredTool.from_function(
            func=list_workspace_documents,
            name="list_workspace_documents",
            description=(
                "title、形式、collection、roleが質問で指定された場合に候補を絞り、"
                "opaque document IDを返す。空文字はfilterなしを表す。"
            ),
            args_schema=ListDocumentsInput,
        ),
        StructuredTool.from_function(
            func=search_workspace_documents,
            name="search_workspace_documents",
            description="発見・列挙済みdocument IDだけを対象にsemantic searchする。",
            args_schema=SearchDocumentsInput,
        ),
        StructuredTool.from_function(
            func=read_document_section,
            name="read_document_section",
            description="Plain text文書から最大200行を追加取得する。",
            args_schema=ReadDocumentSectionInput,
        ),
    ]
