"""Define bounded inputs for the registered document search tools."""

from pydantic import BaseModel, ConfigDict, Field


class _StrictInput(BaseModel):
    """Reject undeclared arguments in model-generated tool calls."""

    model_config = ConfigDict(extra="forbid")


class ListDocumentsInput(_StrictInput):
    """Filter the search scope by public metadata."""

    name_contains: str = Field(max_length=200)
    extensions: list[str] = Field(max_length=12)
    collection: str = Field(max_length=100)
    role: str = Field(max_length=100)
    limit: int = Field(ge=1, le=50)


class DiscoverDocumentsInput(_StrictInput):
    """Search across the workspace without knowing the document name."""

    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(ge=1, le=10)


class SearchDocumentsInput(_StrictInput):
    """Restrict vector search to previously listed document IDs."""

    query: str = Field(min_length=1, max_length=500)
    document_ids: list[str] = Field(min_length=1, max_length=20)
    limit: int = Field(ge=1, le=10)


class ReadDocumentSectionInput(_StrictInput):
    """Fetch more lines from a plain-text document."""

    document_id: str = Field(pattern=r"^doc_[0-9a-f]{32,64}$")
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
