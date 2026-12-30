"""Define strict query and result schemas for retrieval evaluation."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

RetrievalCategory = Literal[
    "exact_identifier",
    "paraphrase",
    "titleless",
    "multi_document",
]
RetrievalSplit = Literal["calibration", "evaluation"]


class ExpectedChunk(BaseModel):
    """Minimum content required in a top chunk of an expected document."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(pattern=r"^doc_[a-f0-9]{64}$")
    required_terms: list[str] = Field(min_length=1, max_length=5)

    @field_validator("required_terms")
    @classmethod
    def validate_terms(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value or len(value) > 80 for value in normalized):
            raise ValueError("required_termsは1文字以上80文字以下にしてください")
        if len(normalized) != len(set(normalized)):
            raise ValueError("required_termsを重複させないでください")
        return normalized


class RetrievalCase(BaseModel):
    """Search query linked to one or more expected documents."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(pattern=r"^retrieval_[a-z0-9_]{3,64}$")
    category: RetrievalCategory
    split: RetrievalSplit = "evaluation"
    query: str = Field(min_length=1, max_length=500)
    expected_document_ids: list[str] = Field(min_length=1, max_length=10)
    expected_chunks: list[ExpectedChunk] = Field(min_length=1, max_length=10)

    @field_validator("expected_document_ids")
    @classmethod
    def validate_document_ids(cls, values: list[str]) -> list[str]:
        if any(not value.startswith("doc_") for value in values):
            raise ValueError("expected_document_idsにはopaque document IDが必要です")
        if len(values) != len(set(values)):
            raise ValueError("expected_document_idsを重複させないでください")
        return values

    @field_validator("expected_chunks")
    @classmethod
    def validate_chunk_documents(
        cls,
        values: list[ExpectedChunk],
    ) -> list[ExpectedChunk]:
        document_ids = [value.document_id for value in values]
        if len(document_ids) != len(set(document_ids)):
            raise ValueError("expected_chunksのdocument_idを重複させないでください")
        return values

    @model_validator(mode="after")
    def validate_chunk_coverage(self) -> "RetrievalCase":
        chunk_document_ids = {value.document_id for value in self.expected_chunks}
        if chunk_document_ids != set(self.expected_document_ids):
            raise ValueError("期待資料ごとにexpected_chunksを定義してください")
        return self


class RetrievalSuite(BaseModel):
    """Fixed queries for comparing results on one corpus version."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    corpus_id: str
    corpus_version: str
    cases: list[RetrievalCase] = Field(min_length=24)

    @field_validator("cases")
    @classmethod
    def validate_coverage(cls, values: list[RetrievalCase]) -> list[RetrievalCase]:
        if len({case.case_id for case in values}) != len(values):
            raise ValueError("case_idを重複させないでください")
        categories = {case.category for case in values}
        required = {"exact_identifier", "paraphrase", "titleless", "multi_document"}
        if categories != required:
            raise ValueError("4種類すべての検索categoryが必要です")
        for split in ("calibration", "evaluation"):
            split_categories = {case.category for case in values if case.split == split}
            if split_categories != required:
                raise ValueError(f"{split}には4種類すべてのcategoryが必要です")
        return values


class RetrievalMetrics(BaseModel):
    """Fixed metrics for a single ranking."""

    model_config = ConfigDict(extra="forbid")

    recall_at_1: float = Field(ge=0, le=1)
    recall_at_3: float = Field(ge=0, le=1)
    recall_at_5: float = Field(ge=0, le=1)
    recall_at_10: float = Field(ge=0, le=1)
    reciprocal_rank: float = Field(ge=0, le=1)
    complete_at_1: bool
    complete_at_3: bool
    complete_at_5: bool
    complete_at_10: bool


class RetrievalCaseResult(BaseModel):
    """Baseline and hybrid rankings for one question."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    category: RetrievalCategory
    split: RetrievalSplit = "evaluation"
    expected_document_ids: list[str]
    semantic_document_ids: list[str] = Field(max_length=10)
    hybrid_document_ids: list[str] = Field(max_length=10)
    semantic_chunk_coverage_at_10: float = Field(ge=0, le=1)
    hybrid_chunk_coverage_at_10: float = Field(ge=0, le=1)
    semantic: RetrievalMetrics
    hybrid: RetrievalMetrics


class RetrievalRun(BaseModel):
    """Retrieval run retaining the conditions needed for comparison."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    git_revision: str
    corpus_id: str
    corpus_version: str
    suite_sha256: str
    snapshot_id: str
    index_fingerprint: str
    embedding_model: str
    retrieval_version: str
    started_at: str
    finished_at: str
    results: list[RetrievalCaseResult]


__all__ = [
    "ExpectedChunk",
    "RetrievalCase",
    "RetrievalCaseResult",
    "RetrievalMetrics",
    "RetrievalRun",
    "RetrievalSuite",
]
