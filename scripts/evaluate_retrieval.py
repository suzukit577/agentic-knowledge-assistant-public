"""Compare and save search rankings for public sources without calling the answer model."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess  # nosec B404
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rag_app.corpus_registry import load_registered_manifest
from rag_app.hybrid_retrieval import RETRIEVAL_VERSION, HybridVectorStore
from rag_app.index_manager import get_vector_store
from rag_app.index_state import DEFAULT_EMBEDDING_MODEL, build_index_fingerprint
from rag_app.retrieval_evaluation import (
    evaluate_case,
    load_retrieval_suite,
    summarize_retrieval_run,
    validate_retrieval_target,
    write_retrieval_run,
)
from rag_app.retrieval_evaluation_models import RetrievalRun
from rag_app.settings import DEMO_CORPUS, ROOT, USER_DOCUMENTS_DIR
from rag_app.workspace_discovery import discover_workspace

DEFAULT_CASES = ROOT / "evals" / "public-corpus" / "retrieval-cases.json"
DEFAULT_RUNS = ROOT / "evals" / "public-corpus" / "retrieval-runs"


def main(argv: list[str] | None = None) -> int:
    """Run retrieval after preflight and reflect quality checks in the exit status."""

    arguments = _parse_arguments(argv)
    suite, suite_sha256 = load_retrieval_suite(arguments.cases)
    manifest = load_registered_manifest(DEMO_CORPUS)
    snapshot = discover_workspace(
        manifest, DEMO_CORPUS.current_root, USER_DOCUMENTS_DIR
    )
    try:
        validate_retrieval_target(suite, manifest, snapshot)
    except ValueError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print(json.dumps({"error": "OPENAI_API_KEY_required"}), file=sys.stderr)
        return 2
    semantic_store = get_vector_store(snapshot, api_key)
    retriever = HybridVectorStore(semantic_store)
    started_at = _utc_now()
    results = [evaluate_case(case, retriever) for case in suite.cases]
    fingerprint = build_index_fingerprint(snapshot.snapshot_id)
    run = RetrievalRun(
        run_id=f"retrieval_{uuid4().hex}",
        git_revision=_git_revision(),
        corpus_id=manifest.corpus_id,
        corpus_version=manifest.corpus_version,
        suite_sha256=suite_sha256,
        snapshot_id=snapshot.snapshot_id,
        index_fingerprint=fingerprint.fingerprint,
        embedding_model=DEFAULT_EMBEDDING_MODEL,
        retrieval_version=RETRIEVAL_VERSION,
        started_at=started_at,
        finished_at=_utc_now(),
        results=results,
    )
    output = arguments.output or DEFAULT_RUNS / f"{run.run_id}.json"
    write_retrieval_run(output, run)
    summary = {
        "output": _display_path(output),
        "snapshot_id": run.snapshot_id,
        **summarize_retrieval_run(run),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["quality_failure_count"] == 0 else 1


def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare retrieval rankings on the public corpus."
    )
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path)
    return parser.parse_args(argv)


def _git_revision() -> str:
    git_executable = shutil.which("git")
    if git_executable is None:
        return "unknown"
    try:
        revision = subprocess.run(  # nosec
            [git_executable, "rev-parse", "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        dirty = subprocess.run(  # nosec
            [git_executable, "status", "--porcelain", "--untracked-files=normal"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        return f"{revision}-dirty" if dirty else revision
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path.resolve())


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


if __name__ == "__main__":
    raise SystemExit(main())
