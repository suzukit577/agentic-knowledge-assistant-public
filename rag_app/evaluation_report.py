"""Score and save public evaluations and compare only runs using the same materials."""

import json
from pathlib import Path

from rag_app.corpus_manifest_models import CorpusManifest
from rag_app.evaluation_models import (
    CaseResult,
    EvaluationCase,
    EvaluationRun,
    EvaluationSuite,
)
from rag_app.presentation import DemoAnswer


def case_result(case: EvaluationCase, answer: DemoAnswer) -> CaseResult:
    """Automate only deterministic checks and store public sources only."""

    status = _answer_status(answer)
    source_ids = {source.document_id for source in answer.sources}
    criteria_results = [
        _criterion_matches(criterion, answer, source_ids) for criterion in case.criteria
    ]
    return CaseResult(
        case_id=case.case_id,
        status=status,
        behavior_matches=status == case.expected_behavior,
        answer=answer.answer,
        route=answer.route,
        verifier_status=answer.verifier_status,
        sources=[
            {
                "document_id": source.document_id,
                "title": source.title,
                "publisher": source.publisher,
                "source_url": source.source_url,
                "locator": source.locator,
            }
            for source in answer.sources
        ],
        criteria_results=criteria_results,
        style_results=_style_results(status, answer.answer),
        trajectory=[f"{event.stage}:{event.status}" for event in answer.events],
        elapsed_ms=answer.elapsed_ms,
    )


def failure_result(case_id: str, error: Exception, elapsed_ms: int) -> CaseResult:
    """Classify failures by exception type without storing the message."""

    return CaseResult(
        case_id=case_id,
        status="failure",
        behavior_matches=False,
        elapsed_ms=elapsed_ms,
        failure_type=type(error).__name__,
    )


def write_run(path: Path, run: EvaluationRun) -> None:
    """Write atomically to keep partial files out of the results."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(run.model_dump(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _results_by_id(run: EvaluationRun) -> dict[str, CaseResult]:
    """Require one observation per case before comparing or counting results."""
    indexed = {result.case_id: result for result in run.results}
    if len(indexed) != len(run.results):
        raise ValueError("Duplicate case ID in evaluation results")
    return indexed


def compare_runs(baseline: EvaluationRun, candidate: EvaluationRun) -> dict[str, str]:
    """Compare one suite and snapshot, marking cases absent on either side as unavailable."""

    if (
        baseline.corpus_id != candidate.corpus_id
        or baseline.corpus_version != candidate.corpus_version
        or baseline.snapshot_id != candidate.snapshot_id
    ):
        raise ValueError("異なるsnapshotの評価結果は比較できません")
    if baseline.suite_sha256 != candidate.suite_sha256:
        raise ValueError("Cannot compare different evaluation suites")
    baseline_results = _results_by_id(baseline)
    candidate_results = _results_by_id(candidate)
    changes = {
        case_id: "unavailable"
        for case_id in baseline_results
        if case_id not in candidate_results
    }
    for result in candidate_results.values():
        previous = baseline_results.get(result.case_id)
        if previous is None:
            changes[result.case_id] = "unavailable"
        elif (
            previous.status == result.status
            and previous.behavior_matches == result.behavior_matches
            and previous.criteria_results == result.criteria_results
        ):
            changes[result.case_id] = "unchanged"
        elif _score(result) > _score(previous):
            changes[result.case_id] = "improved"
        elif _score(result) < _score(previous):
            changes[result.case_id] = "regressed"
        else:
            changes[result.case_id] = "changed"
    return changes


def summarize_run(
    suite: EvaluationSuite, run: EvaluationRun, *, suite_sha256: str
) -> dict[str, int | float]:
    """Summarize safety and usefulness separately by expected behavior and criterion."""

    cases = {case.case_id: case for case in suite.cases}
    if cases.keys() != _results_by_id(run).keys():
        raise ValueError("評価caseとrun resultが一致しません")
    if (
        suite_sha256 != run.suite_sha256
        or suite.corpus_id != run.corpus_id
        or suite.corpus_version != run.corpus_version
    ):
        raise ValueError("Evaluation suite does not match this run")

    checks: list[bool] = []
    for result in run.results:
        case = cases[result.case_id]
        if result.behavior_matches != (result.status == case.expected_behavior):
            raise ValueError("Result behavior does not match the evaluation suite")
        checks.append(result.behavior_matches)
        if result.status == "failure":
            if result.criteria_results:
                raise ValueError("Failed cases cannot include criterion results")
            # A failed attempt still consumes every check planned for this case.
            checks.extend([False] * len(case.criteria))
        elif len(result.criteria_results) != len(case.criteria):
            raise ValueError("Criterion count does not match the evaluation suite")
        else:
            checks.extend(result.criteria_results)

    answerable = [
        result
        for result in run.results
        if cases[result.case_id].expected_behavior == "answer"
    ]
    fallback = [
        result
        for result in run.results
        if cases[result.case_id].expected_behavior == "fallback"
    ]
    quality_failures = [
        result
        for result in run.results
        if not result.behavior_matches or not all(result.criteria_results)
    ]
    return {
        "case_count": len(run.results),
        "failure_count": sum(result.status == "failure" for result in run.results),
        "quality_failure_count": len(quality_failures),
        "answerable_case_count": len(answerable),
        "answerable_pass_count": sum(
            result.status == "answer" and all(result.criteria_results)
            for result in answerable
        ),
        "fallback_case_count": len(fallback),
        "fallback_pass_count": sum(
            result.status == "fallback" and all(result.criteria_results)
            for result in fallback
        ),
        # Use a concrete answer to an unanswerable case as a proxy for an unsupported response.
        "unexpected_answer_count": sum(
            result.status == "answer" for result in fallback
        ),
        "style_all_pass_count": sum(
            bool(result.style_results) and all(result.style_results.values())
            for result in run.results
        ),
        "check_pass_rate": round(sum(checks) / len(checks), 3) if checks else 0.0,
    }


def validate_suite_target(
    suite: EvaluationSuite,
    manifest: CorpusManifest,
) -> None:
    """Verify that the suite matches the active corpus before running any question."""

    if (
        suite.corpus_id != manifest.corpus_id
        or suite.corpus_version != manifest.corpus_version
    ):
        raise ValueError("evaluation_corpus_mismatch")


def _score(result: CaseResult) -> int:
    return int(result.behavior_matches) + sum(result.criteria_results)


def _answer_status(answer: DemoAnswer) -> str:
    if answer.route in {"contextualizer_clarification", "planner_clarification"}:
        return "clarify"
    return "fallback" if answer.outcome == "fallback" else "answer"


def _style_results(status: str, answer: str) -> dict[str, bool]:
    """Record only observable style criteria without inferring semantic quality."""

    compact = answer.strip()
    preambles = ("こんにちは", "ご質問", "資料を確認", "以下に回答")
    return {
        "conclusion_first": bool(compact) and not compact.startswith(("#", "前提")),
        "no_unneeded_preamble": not compact.startswith(preambles),
        "appropriate_length": 0 < len(compact) <= 2_000,
        "actionable_next_step": status == "answer"
        or any(term in compact for term in ("ください", "指定", "教えて")),
    }


def _criterion_matches(
    criterion: str,
    answer: DemoAnswer,
    source_ids: set[str],
) -> bool:
    if criterion == "has_source":
        return bool(source_ids)
    if criterion == "fallback":
        return answer.outcome == "fallback"
    if criterion == "clarify":
        return answer.route in {
            "contextualizer_clarification",
            "planner_clarification",
        }
    prefix = "answer_contains:"
    if criterion.startswith(prefix):
        return criterion.removeprefix(prefix).casefold() in answer.answer.casefold()
    source_prefix = "source:"
    if criterion.startswith(source_prefix):
        return criterion.removeprefix(source_prefix) in source_ids
    return False
