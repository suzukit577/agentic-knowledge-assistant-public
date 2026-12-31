"""Evaluate fixed questions on public documents and save results locally."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil

# Use only fixed Git revision commands without a shell or user input.
import subprocess  # nosec B404
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from uuid import uuid4

# Add the root to the import path only at this entry point for direct script execution.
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
    """Run questions in order and retain a result for every case even after failures."""

    arguments = _parse_arguments(argv)
    suite_content = arguments.cases.read_bytes()
    suite = EvaluationSuite.model_validate_json(suite_content)
    suite_sha256 = hashlib.sha256(suite_content).hexdigest()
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
            # Continue evaluation after errors, recording only the exception type without provider text.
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
        suite_sha256=suite_sha256,
        started_at=started_at,
        finished_at=_utc_now(),
        results=results,
    )
    output = arguments.output or DEFAULT_RUNS / f"{run.run_id}.json"
    write_run(output, run)
    saved_path = output.resolve()
    summary = {
        "output": str(saved_path.relative_to(ROOT))
        if saved_path.is_relative_to(ROOT)
        else output.name,
        "snapshot_id": run.snapshot_id,
        **summarize_run(suite, run, suite_sha256=suite_sha256),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["quality_failure_count"] == 0 else 1


def _parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the benchmark on the public corpus."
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
        # Flag uncommitted changes so the revision alone cannot imply reproducibility.
        return f"{revision}-dirty" if dirty else revision
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _prompt_sha256() -> str:
    """Fingerprint prompt source files in stable order."""

    digest = hashlib.sha256()
    for path in PROMPT_SOURCES:
        digest.update(path.relative_to(ROOT).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
