"""Notebookの調査処理を、入力形式が固定されたLangChainツールとして公開する"""

from langchain_core.tools import BaseTool, StructuredTool

from rag_app.tools.notebook_helpers import _tool_result
from rag_app.tools.notebook_models import (
    AnalyzeImageInput,
    InspectNotebookInput,
    ListArtifactsInput,
    SearchNotebookInput,
)

# tool説明とartifact読込を分離し、read-only境界を追いやすくする


def create_notebook_tools(toolkit) -> list[BaseTool]:
    """固定済みsnapshotのNotebookと画像だけを扱うtool群を返す"""

    def list_analysis_artifacts(
        name_contains: str,
        extensions: list[str],
        limit: int,
    ) -> dict:
        """Snapshot内のNotebook・画像を列挙してopaque IDを返す"""

        return _tool_result(
            lambda: toolkit.list_artifacts(name_contains, extensions, limit)
        )

    def inspect_notebook(notebook_id: str) -> dict:
        """Notebookのcell構造と保存済みoutput種別を確認する"""

        return _tool_result(lambda: toolkit.inspect_notebook(notebook_id))

    def search_notebook_cells(
        notebook_id: str,
        query: str,
        limit: int,
    ) -> dict:
        """Notebookのsourceと保存済みtext outputをcell単位で検索する"""

        return _tool_result(
            lambda: toolkit.search_notebook_cells(notebook_id, query, limit)
        )

    def analyze_analysis_image(
        image_id: str,
        context_notebook_id: str,
        context_cell_numbers: list[int],
    ) -> dict:
        """選択したPNGまたは保存済みNotebook画像をVisionで読む"""

        return _tool_result(
            lambda: toolkit.analyze_image(
                image_id,
                context_notebook_id,
                context_cell_numbers,
            )
        )

    return [
        StructuredTool.from_function(
            func=list_analysis_artifacts,
            name="list_analysis_artifacts",
            description=(
                "調査の最初に必ず使う。snapshot内のNotebookと画像を列挙し、"
                "一時artifact IDを返す。"
            ),
            args_schema=ListArtifactsInput,
        ),
        StructuredTool.from_function(
            func=inspect_notebook,
            name="inspect_notebook",
            description=(
                "Notebook codeを実行せず、cell順序、source概要、保存済みoutput種別を確認する。"
            ),
            args_schema=InspectNotebookInput,
        ),
        StructuredTool.from_function(
            func=search_notebook_cells,
            name="search_notebook_cells",
            description=(
                "Notebook codeを実行せず、cell sourceと保存済みtext outputを検索する。"
                "保存済み画像があるcellではimage IDも返す。"
            ),
            args_schema=SearchNotebookInput,
        ),
        StructuredTool.from_function(
            func=analyze_analysis_image,
            name="analyze_analysis_image",
            description=(
                "質問に必要な1画像だけをVision解析する。必要なら先に検索したNotebook"
                "cell番号をcontextとして添える。"
            ),
            args_schema=AnalyzeImageInput,
        ),
    ]
