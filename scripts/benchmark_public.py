"""Measure answers, retrieval, latency and API usage for fixed public questions."""

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Event, local
from time import monotonic
from uuid import uuid4

from langchain_core.callbacks import get_usage_metadata_callback

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag_app.application_factory import build_rag_application
from rag_app.corpus_registry import load_registered_manifest
from rag_app.document_loading import CHUNKING_VERSION, RECURSIVE_VERSION
from rag_app.index_manager import index_path
from rag_app.evaluation_models import EvaluationSuite
from rag_app.evaluation_report import case_result, failure_result, validate_suite_target
from rag_app.index_state import build_index_fingerprint, index_matches
from rag_app.settings import DEMO_CORPUS, INDEX_DIR, USER_DOCUMENTS_DIR
from rag_app.workspace_discovery import discover_workspace
from scripts.evaluate_public_corpus import _git_revision, _prompt_sha256, _utc_now

BASE = ROOT / "evals/public-corpus"
# Standard USD rates per million tokens checked on 2026-12-19 for input, cached input and output.
RATES = {"gpt-5.5": (5, 0.5, 30), "gpt-4o-mini": (0.15, 0.075, 0.60)}
EMBEDDING_RATE = 0.13


def estimate_usd(usage, embedding_tokens):
    """Apply standard short-context rates to request totals and omit prices for unsupported models."""

    total = embedding_tokens * EMBEDDING_RATE
    if not usage or embedding_tokens < 0:
        return None
    for name, counts in usage.items():
        model = re.sub(r"-\d{4}-\d{2}-\d{2}$", "", name)
        if model not in RATES:
            return None
        price, discount, output = RATES[model]
        cached = counts.get("input_token_details", {}).get("cache_read", 0)
        inputs = counts.get("input_tokens")
        outputs = counts.get("output_tokens")
        if (
            inputs is None
            or outputs is None
            or not 0 <= cached <= inputs
            or outputs < 0
        ):
            return None
        total += (inputs - cached) * price + cached * discount + outputs * output
    return round(total / 1_000_000, 9)


class EmbeddingUsage:
    """Count only input tokens from embedding responses and return the original responses."""

    def __init__(self, client):
        self.client = client
        self.tokens = 0

    def create(self, **kwargs):
        result = self.client.create(**kwargs)
        self.tokens += result.usage.prompt_tokens
        return result


def check_public_index(suite, *, require_ready=True, chunking_version=CHUNKING_VERSION):
    """Check the corpus and questions and require a prepared index for measurement."""

    manifest = load_registered_manifest(DEMO_CORPUS)
    validate_suite_target(suite, manifest)
    snapshot = discover_workspace(
        manifest, DEMO_CORPUS.current_root, USER_DOCUMENTS_DIR
    )
    ids = {doc.document_id for doc in snapshot.documents}
    if any(doc.collection != manifest.corpus_id for doc in snapshot.documents):
        raise ValueError("benchmark_requires_public_documents_only")
    if any(not set(c.required_document_ids) <= ids for c in suite.cases):
        raise ValueError("unknown_expected_document")
    state = build_index_fingerprint(
        snapshot.snapshot_id, chunking_version=chunking_version
    )
    if require_ready and not index_matches(
        index_path(INDEX_DIR, chunking_version), state
    ):
        raise ValueError("prepare_public_index_first")
    return state


def credit_exhausted(error: Exception) -> bool:
    """Distinguish insufficient credit by its explicit type or code from ordinary rate limits."""
    return getattr(error, "type", None) == "insufficient_quota" or getattr(
        error, "code", None
    ) in ("insufficient_quota", "credit_balance_exhausted")


def measure(app, meter, case, trial, quota_exhausted: Event):
    """Separate retrieval-only trials from application runs and omit exception messages."""

    before = meter.tokens
    started = monotonic()
    with get_usage_metadata_callback() as cb:
        try:
            result = case_result(case, app.answer(case.question))
        except Exception as error:  # noqa: BLE001
            if credit_exhausted(error):
                quota_exhausted.set()
            result = failure_result(
                case.case_id, error, round((monotonic() - started) * 1000)
            )
    answer_tokens = meter.tokens - before
    usage = cb.usage_metadata
    ranking = None
    retrieval_error = None
    if trial == 1 and case.required_document_ids and quota_exhausted.is_set():
        retrieval_error = "skipped_insufficient_quota"
    elif trial == 1 and case.required_document_ids:
        try:
            docs = app.vector_store.similarity_search(case.question, k=10)
            ranking = list(dict.fromkeys(d.metadata["document_id"] for d in docs))
        except Exception as error:  # noqa: BLE001
            if credit_exhausted(error):
                quota_exhausted.set()
            retrieval_error = type(error).__name__
    return dict(
        trial=trial,
        result=result.model_dump(),
        ranking=ranking,
        retrieval_error=retrieval_error,
        usage=usage,
        answer_embedding_tokens=answer_tokens,
        search_embedding_tokens=meter.tokens - before - answer_tokens,
        estimated_answer_usd=estimate_usd(usage, answer_tokens),
    )


def planned_trials(suite):
    """Run every question once and repeat only the first two."""

    return [(c, 1) for c in suite.cases] + [
        (c, t) for t in (2, 3) for c in suite.cases[:2]
    ]


def main():
    """Give each thread its own application so a single instance never handles concurrent questions."""

    parser = argparse.ArgumentParser()
    parser.add_argument("suite", choices=["guidelines", "gif", "english"])
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="Check public documents only and build the index if needed. The embedding API incurs charges.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Use the pre-section splitter with the current reranker",
    )
    args = parser.parse_args()
    version = RECURSIVE_VERSION if args.recursive else CHUNKING_VERSION
    content = (BASE / f"{args.suite}-holdout.json").read_bytes()
    suite = EvaluationSuite.model_validate_json(content)
    state = check_public_index(
        suite, require_ready=not args.prepare, chunking_version=version
    )
    if args.prepare:
        build_rag_application(
            expected_snapshot_id=state.snapshot_id, chunking_version=version
        )
        print("READY", state.fingerprint)
        return 0
    worker = local()
    quota_exhausted = Event()

    def run(case, trial):
        if quota_exhausted.is_set():
            return None
        if not hasattr(worker, "app"):
            app = build_rag_application(
                expected_snapshot_id=state.snapshot_id, chunking_version=version
            )
            if (
                app.snapshot.snapshot_id != state.snapshot_id
                or app.index_fingerprint != state.fingerprint
            ):
                raise ValueError("benchmark_index_changed")
            embedding = app.vector_store.embeddings
            worker.meter = EmbeddingUsage(embedding.client)
            embedding.client = worker.meter
            worker.app = app
        if quota_exhausted.is_set():
            return None
        entry = measure(worker.app, worker.meter, case, trial, quota_exhausted)
        entry.update(
            model=worker.app.model_name,
            conversation_model=worker.app.conversation_model_name,
        )
        return entry

    tasks = planned_trials(suite)
    path = BASE / "runs" / f"benchmark_{args.suite}_{uuid4().hex}.jsonl"
    path.parent.mkdir(exist_ok=True, parents=True)
    header = dict(
        suite_sha256=hashlib.sha256(content).hexdigest(),
        git_revision=_git_revision(),
        snapshot_id=state.snapshot_id,
        index_fingerprint=state.fingerprint,
        chunking_version=version,
        started_at=_utc_now(),
        prompt_sha256=_prompt_sha256(),
        workers=args.workers,
        expected=len(tasks),
        corpus_id=suite.corpus_id,
        corpus_version=suite.corpus_version,
    )
    failed = 0
    with (
        path.open("x", encoding="utf-8") as f,
        ThreadPoolExecutor(max_workers=args.workers) as pool,
    ):
        print(json.dumps(header), file=f, flush=True)
        print("READY", path.name, header["git_revision"], flush=True)
        futures = [pool.submit(run, c, t) for c, t in tasks]
        for i, future in enumerate(as_completed(futures), 1):
            row = future.result()
            if row is None:
                continue
            print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
            error = row["result"]["failure_type"] or row["retrieval_error"]
            failed += int(bool(error))
            print(
                "PROGRESS",
                i,
                len(tasks),
                error or "ok",
                row["estimated_answer_usd"],
                flush=True,
            )
    if quota_exhausted.is_set():
        print("STOPPED", path.name, "insufficient_quota")
        return 1
    print("DONE", path.name, failed)
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
