"""Public API response contracts."""

from typing import Literal

from pydantic import BaseModel
from app.retrieval.models import RetrievedFact
from app.graph.models import EntityType


class ServiceInfo(BaseModel):
    name: str
    version: str
    docs: str = "/docs"
    health: str = "/health"


class Health(BaseModel):
    status: Literal["healthy", "degraded"]
    application: Literal["available"] = "available"
    neo4j: Literal["connected", "unavailable"]
    source_ready: bool
    vector_index_ready: bool
    vector_backend: str | None = None
    vector_index_name: str | None = None
    embedding_model: str | None = None
    embedding_dimensions: int | None = None
    embedded_evidence_count: int | None = None
    retrieval_ready: bool = False
    embedding_ready: bool
    graph_ready: bool
    gemini_configured: bool
    gemini_model: str | None
    gemini_model_confirmed: bool
    gemini_generation_verified: bool
    gemini_last_error: str | None
    qa_ready: bool


class GraphNode(BaseModel):
    canonical_id: str
    entity_type: EntityType
    category: str
    original_values: list[str]
    review_required: bool


class Subgraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[RetrievedFact]
