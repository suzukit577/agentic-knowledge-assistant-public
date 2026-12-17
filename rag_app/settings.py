"""アプリ全体で共有する文書保存先と検索索引の設定"""

import os
from pathlib import Path

from dotenv import load_dotenv

from rag_app.corpus_registry import DEFAULT_CORPUS_ID, resolve_corpus

ROOT = Path(__file__).resolve().parent.parent
# path設定もmodule import時に確定するため、個別factoryより先にprojectの.envを読む
# override=Falseにより、CIやshellで明示した環境変数をlocal fileより優先する
load_dotenv(ROOT / ".env", override=False)

# 相対指定を起動directoryに依存させず、同じ設定から同じworkspaceを参照する


def _configured_path(environment_name: str, default: Path) -> Path:
    """環境変数の相対pathをproject root基準の絶対pathへ解決する"""

    configured = os.environ.get(environment_name)
    if not configured:
        return default.resolve()
    candidate = Path(configured).expanduser()
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    return candidate.resolve()


DOCUMENTS_DIR = _configured_path("RAG_DOCUMENT_ROOT", ROOT / "data" / "documents")
DEMO_CORPUS_ID = os.environ.get("RAG_DEMO_CORPUS", DEFAULT_CORPUS_ID)
DEMO_CORPUS = resolve_corpus(
    DEMO_CORPUS_ID,
    project_root=ROOT,
    documents_root=DOCUMENTS_DIR,
)
DEMO_DOCUMENTS_DIR = DEMO_CORPUS.installation_root
DEMO_CURRENT_DIR = DEMO_CORPUS.current_root
USER_DOCUMENTS_DIR = DOCUMENTS_DIR / "user"
INDEX_DIR = _configured_path("RAG_INDEX_ROOT", ROOT / "cache" / "vector-index")
INDEX_READY_FILE = INDEX_DIR / ".complete"
DEMO_MANIFEST_PATH = DEMO_CORPUS.manifest_path

UNKNOWN_ANSWER = (
    "資料からは十分な根拠を確認できませんでした。"
    "対象の資料名や、確認したい条件をもう少し具体的に教えてください。"
)
