"""Expose read-only aggregation for the selected CSV."""

from rag_app.tools.csv_aggregation import CsvAggregationMixin
from rag_app.tools.csv_core import CsvCoreMixin
from rag_app.tools.csv_extreme import CsvExtremeMixin
from rag_app.tools.csv_factory import create_csv_tools
from rag_app.tools.csv_models import (
    AggregateInput,
    CsvDocumentInput,
    DistinctValuesInput,
    FilterCondition,
    GroupExtremeInput,
    ListCsvDocumentsInput,
    NearestRowsInput,
)
from rag_app.tools.csv_workspace import CsvWorkspaceToolkit
from rag_app.workspace_models import DocumentWorkspaceSnapshot


# Keep public imports stable and separate the calculation code.
class CsvToolkit(CsvCoreMixin, CsvAggregationMixin, CsvExtremeMixin):
    """Work on a single CSV resolved by ID."""


def create_csv_workspace(
    snapshot: DocumentWorkspaceSnapshot,
    vector_store=None,
) -> CsvWorkspaceToolkit:
    """Connect the snapshot to the CSV calculation engine."""

    return CsvWorkspaceToolkit(snapshot, CsvToolkit, vector_store)


__all__ = [
    "AggregateInput",
    "CsvDocumentInput",
    "CsvToolkit",
    "CsvWorkspaceToolkit",
    "DistinctValuesInput",
    "FilterCondition",
    "GroupExtremeInput",
    "ListCsvDocumentsInput",
    "NearestRowsInput",
    "create_csv_tools",
    "create_csv_workspace",
]
