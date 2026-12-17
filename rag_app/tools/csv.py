"""選択したCSVを読み取り専用で集計する機能の公開窓口"""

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


# 公開importを維持したまま、計算責務を独立moduleへ分割する
class CsvToolkit(CsvCoreMixin, CsvAggregationMixin, CsvExtremeMixin):
    """ID解決済みの1つのCSVだけを対象にする"""


def create_csv_workspace(
    snapshot: DocumentWorkspaceSnapshot,
    vector_store=None,
) -> CsvWorkspaceToolkit:
    """SnapshotとCSV計算本体を組み合わせる"""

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
