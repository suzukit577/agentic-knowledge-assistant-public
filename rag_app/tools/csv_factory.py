"""CSVの集計処理を、入力形式が固定されたLangChainツールとして公開する"""

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.csv_models import (
    AggregateInput,
    CsvDocumentInput,
    DistinctValuesInput,
    FilterCondition,
    GroupExtremeInput,
    ListCsvDocumentsInput,
    NearestRowsInput,
)
from rag_app.tools.tabular_discovery import DiscoverTabularInput

# モデルへ見せる操作と計算本体を分け、公開する引数と返り値をこの層だけで確認できるようにする


def create_csv_tools(workspace_toolkit) -> list[BaseTool]:
    """Snapshot内のCSVだけを操作するstrict-compatible tool群を返す"""

    def result(callable_):
        try:
            return callable_()
        except (KeyError, TypeError, ValueError) as error:
            # 例外文にlocal pathが含まれてもproviderへ送らない
            return {
                "ok": False,
                "error": "tool execution failed",
                "error_type": type(error).__name__,
            }

    def list_csv_documents(name_contains: str, limit: int) -> dict:
        return result(lambda: workspace_toolkit.list_documents(name_contains, limit))

    def discover_csv_documents(query: str, limit: int) -> dict:
        """CSV内容の質問から関連するdocument IDを探す"""

        return result(lambda: workspace_toolkit.discover_documents(query, limit))

    def inspect_csv(document_id: str) -> dict:
        """対象CSVの行数、列名、dtype、欠損、distinct数、数値範囲を返す"""

        return result(lambda: workspace_toolkit.toolkit(document_id).inspect())

    def get_distinct_values(document_id: str, column: str, limit: int) -> dict:
        """指定列のdistinct値を確認する。filter値の表記確認にだけ使用する"""

        return result(
            lambda: workspace_toolkit.toolkit(document_id).distinct_values(
                column, limit
            )
        )

    def aggregate_csv(
        document_id: str,
        filters: list[FilterCondition],
        group_by: list[str],
        value_column: str,
        operation: str,
        sort: str,
        limit: int,
        round_digits: int,
    ) -> dict:
        """filter後の全行に、group集計または全体集計を実行する"""

        return result(
            lambda: workspace_toolkit.toolkit(document_id).aggregate(
                filters,
                group_by,
                value_column,
                operation,
                sort,
                limit,
                round_digits,
            )
        )

    def find_nearest_rows(
        document_id: str,
        filters: list[FilterCondition],
        value_column: str,
        target: float,
        return_columns: list[str],
    ) -> dict:
        """filter後の数値列でtargetに最も近い全行から、指定列だけを返す"""

        return result(
            lambda: workspace_toolkit.toolkit(document_id).nearest_rows(
                filters,
                value_column,
                target,
                return_columns,
            )
        )

    def find_group_extreme(
        document_id: str,
        filters: list[FilterCondition],
        group_by: list[str],
        value_column: str,
        operation: str,
        direction: str,
    ) -> dict:
        """filter後の全groupを比較し、最大または最小のgroupだけを返す"""

        return result(
            lambda: workspace_toolkit.toolkit(document_id).find_group_extreme(
                filters,
                group_by,
                value_column,
                operation,
                direction,
            )
        )

    return [
        StructuredTool.from_function(
            func=discover_csv_documents,
            name="discover_csv_documents",
            description=(
                "CSV内容の質問で最初に使い、列名・先頭値から関連chunkとdocument IDを返す。"
            ),
            args_schema=DiscoverTabularInput,
        ),
        StructuredTool.from_function(
            func=list_csv_documents,
            name="list_csv_documents",
            description=(
                "CSV分析の最初に必ず使用する。Workspace内のCSVを列挙し、"
                "opaque document IDと公開metadataだけを返す。"
            ),
            args_schema=ListCsvDocumentsInput,
        ),
        StructuredTool.from_function(
            func=inspect_csv,
            name="inspect_csv",
            description=(
                "CSV分析の最初に必ず使用する。対象CSVのschemaと行数を返し、"
                "データ行そのものは返さない。"
            ),
            args_schema=CsvDocumentInput,
        ),
        StructuredTool.from_function(
            func=get_distinct_values,
            name="get_distinct_values",
            description=(
                "質問の表記をCSVのfilter値へ対応付ける必要がある場合に使用する。"
                "列名はinspect_csvの結果から選び、limitは1から50にする。"
            ),
            args_schema=DistinctValuesInput,
        ),
        StructuredTool.from_function(
            func=aggregate_csv,
            name="aggregate_csv",
            description=(
                "CSV全行へ安全なfilterと集計を実行する。平均、合計、最小、最大、"
                "件数、中央値、標準偏差、distinct数、およびgroup別集計に対応する。"
                "任意コードや式は受け取らない。"
            ),
            args_schema=AggregateInput,
        ),
        StructuredTool.from_function(
            func=find_nearest_rows,
            name="find_nearest_rows",
            description=(
                "指定したfilter後のデータから、数値列がtargetに最も近い全行を返す。"
                "平均への最近傍では、先にaggregate_csvで平均を取得する。"
            ),
            args_schema=NearestRowsInput,
        ),
        StructuredTool.from_function(
            func=find_group_extreme,
            name="find_group_extreme",
            description=(
                "filter後の全groupを内部で集計・比較し、最大または最小のgroup、"
                "集計値、対象行数を返す。一意な場合だけ決定的answerを返し、"
                "同率・欠損・空集合をstatusで明示する。"
            ),
            args_schema=GroupExtremeInput,
        ),
    ]
