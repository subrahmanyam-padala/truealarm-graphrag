"""Strict provider and public response contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt
from app.retrieval.models import GraphPath, RetrievalMode


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=1000)
    mode: RetrievalMode | None = None


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    INSUFFICIENT = "insufficient_evidence"
    AMBIGUOUS = "ambiguous"
    CONFLICT = "conflict"
    FAILED = "generation_failed"


class DraftClaim(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    key: str = Field(min_length=1, max_length=12)
    text: str = Field(min_length=1, max_length=3000)
    sources: list[str] = Field(min_length=1, max_length=10)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["answered", "insufficient_evidence", "ambiguous", "conflict"]
    claims: list[DraftClaim] = Field(max_length=12)


class Citation(BaseModel):
    evidence_id: str
    document_id: str
    source_file: str
    page_number: PositiveInt
    table_number: PositiveInt | None
    row_index: PositiveInt | None


class AnswerClaim(BaseModel):
    text: str
    evidence_ids: list[str] = Field(min_length=1)
    fact_ids: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)


class AnswerDiagnostics(BaseModel):
    retrieval_time_ms: float | None = None
    generation_time_ms: float | None = None
    validation_time_ms: float | None = None
    total_time_ms: float | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    attempts: int = 0
    regenerations: int = 0
    prompt_version: str


class AnswerResponse(BaseModel):
    question: str
    status: AnswerStatus
    retrieval_mode: RetrievalMode
    answer: str
    claims: list[AnswerClaim] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    graph_paths: list[GraphPath] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    validation: Literal["passed", "abstained", "failed"]
    diagnostics: AnswerDiagnostics | None = None
    error_code: str | None = None


class ServiceError(Exception):
    """Only fixed application error codes cross the API boundary."""

    def __init__(self, code: str, http_status: int = 503):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


class InvalidDraft(ValueError):
    """The provider returned content that cannot be grounded."""
