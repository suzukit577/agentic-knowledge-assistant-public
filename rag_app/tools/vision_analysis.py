"""Read the selected image with only the context required for the investigation."""

from langchain_core.messages import HumanMessage, SystemMessage
from PIL import Image

from rag_app.tools.vision_helpers import _analysis_image_data_url, _parse_json_response

# Send the image with only the explicitly selected notebook cell context.


class AnalysisImageAnalyzer:
    """Send one agent-selected image with notebook context to the Responses API."""

    def __init__(self, model, question: str):
        self.model = (
            model.model_copy(update={"use_responses_api": True})
            if hasattr(model, "model_copy")
            else model
        )
        self.question = question

    def analyze(self, image: Image.Image, locator: str, context: str) -> dict:
        context_block = context or "なし"
        response = self.model.invoke(
            [
                SystemMessage(
                    content=(
                        "分析図の読取担当です。画像と、存在する場合はNotebookの保存済み"
                        "cell contextだけを根拠に回答します。グラフでは軸、凡例、系列、"
                        "最大・最小の位置を確認します。Notebook codeは実行せず、"
                        "画像にない値を推測しません。次のJSONだけを返してください。"
                        '{"answer":"回答","reason":"視覚的根拠"}'
                    )
                ),
                HumanMessage(
                    content=[
                        {
                            "type": "text",
                            "text": (
                                f"# 質問\n{self.question}\n\n"
                                f"# 画像source\n{locator}\n\n"
                                f"# 保存済みNotebook context\n{context_block}"
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": _analysis_image_data_url(image),
                                "detail": "high",
                            },
                        },
                    ]
                ),
            ]
        )
        result = _parse_json_response(response.content)
        answer = result.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("選択画像から回答を取得できませんでした")
        return {
            "answer": answer.strip(),
            "reason": str(result.get("reason", "")).strip(),
            "images_sent_to_api": 1,
        }
