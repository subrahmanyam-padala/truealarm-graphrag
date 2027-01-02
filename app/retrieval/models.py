"""Public retrieval contracts. Relevance and verification are independent."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict, PositiveInt

from app.graph.models import (
    EntityType,
    ExtractionConflict,
    ExtractedRelationship,
    RelationshipType,
)


class RetrievalMode(StrEnum):
    VECTOR = "vector"
    KEYWORD = "keyword"
    GRAPH = "graph"
    HYBRID = "hybrid"


class QueryIntent(StrEnum):
    PRODUCT_LOOKUP = "PRODUCT_LOOKUP"
    COMPATIBILITY = "COMPATIBILITY"
    INCOMPATIBILITY = "INCOMPATIBILITY"
    SPECIFICATION = "SPECIFICATION"
    MULTI_HOP = "MULTI_HOP"
    COMPARISON = "COMPARISON"
    GENERAL_INFORMATION = "GENERAL_INFORMATION"
    UNKNOWN = "UNKNOWN"


class RetrievalRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=1000)
    mode: RetrievalMode | None = None
    top_k: int | None = Field(None, ge=1, le=100)


class QueryAnalysis(BaseModel):
    normalized: str
    intent: QueryIntent
    products: list[str]
    controls: list[str]
    protocols: list[str]
    specifications: list[str]
    concepts: list[str]
    relationships: list[RelationshipType]
    categories: list[str]
    unsupported: bool = False
    unknown_products: list[str] = []


class RetrievedEntity(BaseModel):
    canonical_id: str
    entity_type: EntityType
    category: str
    descriptions: list[str]
    match: Literal["exact", "alias", "category"]
    review_required: bool


class RetrievedFact(ExtractedRelationship):
    fact_id: str
    validation_status: Literal["verified"] = "verified"
    evidence_ids: list[str] = Field(min_length=1)
    subject_scope: str
    members: list[str] = []
    object_label: str


class GraphPath(BaseModel):
    nodes: list[str] = Field(min_length=2, max_length=3)
    predicates: list[RelationshipType]
    fact_ids: list[str]
    evidence_ids: list[list[str]]
    interpretation: Literal["observed_edges_only"] = "observed_edges_only"


class RankingBreakdown(BaseModel):
    score: float
    cosine: float | None = None
    bm25: float | None = None
    graph: float | None = None
    ranks: dict[str, PositiveInt]
    reasons: list[str]


class RetrievedEvidence(BaseModel):
    document_id: str
    evidence_id: str
    source_file: str
    page_number: PositiveInt
    section: str | None
    table_number: PositiveInt | None
    row_index: PositiveInt | None
    text: str
    status: Literal["source", "verified_support", "ambiguous"]
    ranking: RankingBreakdown


class RetrievalDiagnostics(BaseModel):
    vector_backend: str | None = None
    retrieval_time_ms: float = 0
    vector_candidates: int = 0
    keyword_candidates: int = 0
    graph_candidates: int = 0
    context_tokens_estimate: int = 0
    warnings: list[str] = []


class RetrievalResult(BaseModel):
    query: str
    mode: RetrievalMode
    status: Literal[
        "evidence_found", "insufficient_evidence", "ambiguous", "retrieval_failed"
    ]
    query_analysis: QueryAnalysis
    matched_entities: list[RetrievedEntity] = []
    facts: list[RetrievedFact] = []
    evidence: list[RetrievedEvidence] = []
    graph_paths: list[GraphPath] = []
    conflicts: list[ExtractionConflict] = []
    diagnostics: RetrievalDiagnostics
    context: str = ""
