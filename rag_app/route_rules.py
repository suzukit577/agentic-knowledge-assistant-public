"""Resolve format-specific routing choices that the model plan alone cannot settle."""

from rag_app.tools.tabular_discovery import discover_tabular_documents
from rag_app.workspace_models import DocumentCapability, DocumentWorkspaceSnapshot

_STRUCTURAL_DIFF_TERMS = (
    "差分",
    "変更点",
    "改訂",
    "改版",
    "新旧",
    "旧版",
    "新版",
    "version",
)


def select_tabular_route(
    question: str,
    snapshot: DocumentWorkspaceSnapshot,
    vector_store=None,
) -> str | None:
    """Prefer explicit formats and consult table profiles to choose an agent when needed."""

    tabular_documents = tuple(
        document
        for document in snapshot.documents
        if DocumentCapability.TABLE_ANALYSIS in document.capabilities
        and document.extension in {".csv", ".xlsx", ".xlsm"}
    )
    csv_documents = tuple(
        document for document in tabular_documents if document.extension == ".csv"
    )
    spreadsheet_documents = tuple(
        document for document in tabular_documents if document.extension != ".csv"
    )
    normalized_question = question.casefold()
    mentioned = tuple(
        document
        for document in tabular_documents
        if document.title.casefold() in normalized_question
    )
    candidate_documents = mentioned or tabular_documents
    formats = {document.extension for document in candidate_documents}

    # Require an unambiguous selection to avoid aggregating a different document.
    if ".csv" in normalized_question or formats == {".csv"}:
        return "csv" if csv_documents else None
    if any(extension in normalized_question for extension in (".xlsx", ".xlsm")):
        return "spreadsheet" if spreadsheet_documents else None
    if formats and formats <= {".xlsx", ".xlsm"}:
        return "spreadsheet"
    if vector_store is None:
        return None

    # Check table profiles in the active snapshot before asking the user for a file extension.
    try:
        discovery = discover_tabular_documents(
            snapshot,
            vector_store,
            query=question,
            extensions={".csv", ".xlsx", ".xlsm"},
            limit=5,
        )
    except ValueError:
        return None
    first_document_id = discovery["chunks"][0]["document_id"]
    selected = next(
        (
            document
            for document in tabular_documents
            if document.document_id == first_document_id
        ),
        None,
    )
    if selected is None:
        return None
    return "csv" if selected.extension == ".csv" else "spreadsheet"


def requests_structural_diff(question: str) -> bool:
    """Use structural comparison only for requests about locator changes between versions."""

    normalized = question.casefold()
    return any(term in normalized for term in _STRUCTURAL_DIFF_TERMS)
