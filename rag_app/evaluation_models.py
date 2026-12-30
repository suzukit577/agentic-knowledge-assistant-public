"""Define strict formats for public corpus questions and evaluation results."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EvaluationCategory = Literal[
    "single_document",
    "multi_document",
    "table_or_number",
    "unanswerable",
    "format_specific",
]
ExpectedBehavior = Literal["answer", "fallback", "clarify"]


class EvaluationCase(BaseModel):
    """One representative question independent of production."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(pattern=r"^case_[a-z0-9_]{3,64}$")
    category: EvaluationCategory
    question: str = Field(min_length=1, max_length=2_000)
    expected_behavior: ExpectedBehavior
    required_document_ids: list[str] = Field(max_length=10)
    criteria: list[str] = Field(min_length=1, max_length=10)

    @field_validator("required_document_ids")
    @classmethod
    def validate_document_ids(cls, values: list[str]) -> list[str]:
        if any(not value.startswith("doc_") for value in values):
            raise ValueError("required_document_idsにはopaque document IDが必要です")
        if len(values) != len(set(values)):
            raise ValueError("required_document_idsを重複させないでください")
        return values


class EvaluationSuite(BaseModel):
    """Cases evaluated against the same corpus version."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    corpus_id: str
    corpus_version: str
    cases: list[EvaluationCase] = Field(min_length=12)

    @field_validator("cases")
    @classmethod
    def validate_coverage(cls, values: list[EvaluationCase]) -> list[EvaluationCase]:
        if len({case.case_id for case in values}) != len(values):
            raise ValueError("case_idを重複させないでください")
        if len({case.category for case in values}) < 5:
            raise ValueError("5種類すべての評価categoryが必要です")
        return values


class EvaluationSource(BaseModel):
    """Public source eligible for storage in evaluation results."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    title: str
    publisher: str | None = None
    source_url: str | None = None
    locator: str | None = None


class CaseResult(BaseModel):
    """Case result with explicit answer, fallback or failure status."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    status: Literal["answer", "fallback", "clarify", "failure"]
    behavior_matches: bool
    answer: str | None = None
    route: str | None = None
    verifier_status: str | None = None
    sources: list[EvaluationSource] = Field(default_factory=list)
    criteria_results: list[bool] = Field(default_factory=list)
    style_results: dict[str, bool] = Field(default_factory=dict)
    trajectory: list[str] = Field(default_factory=list, max_length=50)
    elapsed_ms: int = Field(ge=0)
    failure_type: str | None = None


class EvaluationRun(BaseModel):
    """Evaluation record retaining the conditions needed for comparison."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    git_revision: str
    corpus_id: str
    corpus_version: str
    snapshot_id: str
    index_fingerprint: str
    model: str
    conversation_model: str
    temperature: float
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    suite_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    started_at: str
    finished_at: str
    results: list[CaseResult]
