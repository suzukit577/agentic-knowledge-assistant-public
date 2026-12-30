"""Share document and index storage settings throughout the application."""

import os
from pathlib import Path

from dotenv import load_dotenv

from rag_app.corpus_registry import DEFAULT_CORPUS_ID, resolve_corpus

ROOT = Path(__file__).resolve().parent.parent
# Load the project's .env before individual factories because imports also resolve path settings.
# Keep override=False to give CI and shell variables precedence over local settings.
load_dotenv(ROOT / ".env", override=False)

# Resolve relative settings consistently across working directories.


def _configured_path(environment_name: str, default: Path) -> Path:
    """Resolve relative environment paths against the project root."""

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
