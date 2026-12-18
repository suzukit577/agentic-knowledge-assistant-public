"""公開資料の固定質問を実行し、ローカルの評価結果へ保存する"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil

# Gitの版を読む固定コマンドだけに使い、シェルや利用者入力は渡さない
import subprocess  # nosec B404
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from uuid import uuid4

# ファイルを直接実行した場合もパッケージを読めるよう、この入口だけでルートを補う
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rag_app.application_factory import build_rag_application
from rag_app.corpus_registry import load_registered_manifest
from rag_app.evaluation_models import EvaluationRun, EvaluationSuite
from rag_app.evaluation_report import (
    case_result,
    failure_result,
    summarize_run,
    validate_suite_target,
    write_run,
)
from rag_app.settings import DEMO_CORPUS, ROOT

DEFAULT_CASES = ROOT / "evals" / "public-corpus" / "cases.json"
DEFAULT_RUNS = ROOT / "evals" / "public-corpus" / "runs"
PROMPT_SOURCES = (
    ROOT / "rag_app" / "application_factory.py",
    ROOT / "rag_app" / "conversation_planner.py",
    ROOT / "rag_app" / "contextualizer.py",
    ROOT / "rag_app" / "route_planner.py",
    ROOT / "rag_app" / "agents" / "runtime.py",
    ROOT / "rag_app" / "agents" / "retrieval.py",
    ROOT / "rag_app" / "agents" / "verifier.py",
)


def main(argv: list[str] | None = None) -> int:
    """質問を順番に実行し、途中で失敗しても全件の結果を残す"""

    arguments = _parse_arguments(argv)
    suite_content = arguments.cases.read_bytes()
    suite = EvaluationSuite.model_validate_json(suite_content)
    manifest = load_registered_manifest(DEMO_CORPUS)
    try:
        validate_suite_target(suite, manifest)
    except ValueError as error:
        print(
            json.dumps(
                {"error": str(error), "corpus_id": manifest.corpus_id},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2
    application = build_rag_application()
    started_at = _utc_now()
    results = []
    for case in suite.cases:
        started = monotonic()
        try:
            answer = application.answer(case.question)
            results.append(case_result(case, answer))
        except Exception as error:  # noqa: BLE001
            # 評価runは途中停止せず、provider本文を含めずに失敗型だけを残す
            elapsed_ms = max(0, round((monotonic() - started) * 1_000))
            results.append(failure_result(case.case_id, error, elapsed_ms))

    run = EvaluationRun(
        run_id=f"run_{uuid4().hex}",
        git_revision=_git_revision(),
        corpus_id=manifest.corpus_id,
        corpus_version=manifest.corpus_version,
        snapshot_id=application.snapshot.snapshot_id,
        index_fingerprint=application.index_fingerprint,
        model=application.model_name,
        conversation_model=getattr(
            application,
            "conversation_model_name",
            application.model_name,
        ),
        temperature=0,
        prompt_sha256=_prompt_sha256(),
        suite_sha256=hashlib.sha256(suite_content).hexdigest(),
        started_at=started_at,
        finished_at=_utc_now(),
        results=results,
    )
    output = arguments.output or DEFAULT_RUNS / f"{run.run_id}.json"
    write_run(output, run)
    summary = {
        "output": str(output.relative_to(ROOT)),
        "snapshot_id": run.snapshot_id,
        **summarize_run(suite, run),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["quality_failure_count"] == 0 else 1


def _parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="公開corpusの代表評価を実行します")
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
        # 未commitの実装で得た結果を、HEADだけから再現可能と誤認させない
        return f"{revision}-dirty" if dirty else revision
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _prompt_sha256() -> str:
    """評価時に使うprompt定義のsourceを安定順でfingerprint化する"""

    digest = hashlib.sha256()
    for path in PROMPT_SOURCES:
        digest.update(path.relative_to(ROOT).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
