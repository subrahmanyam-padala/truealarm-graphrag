"""Domain records independent of the database driver and model SDK."""

from enum import StrEnum
from hashlib import sha256
import json
from typing import Literal

from pydantic import BaseModel, Field, PositiveInt

from app.ingestion.models import DocumentMetadata, EvidenceChunk, ExtractionWarning


def stable_id(prefix: str, *parts: object) -> str:
    payload = json.dumps(
        parts, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return prefix + "_" + sha256(payload.encode()).hexdigest()


class EntityType(StrEnum):
    DOCUMENT = "Document"
    EVIDENCE = "Evidence"
    PRODUCT = "Product"
    CONTROL = "ControlUnit"
    PROTOCOL = "Protocol"
    SPEC = "Specification"
    CONFIG = "Configuration"
    CERT = "Certification"
    FACT = "Fact"


class RelationshipType(StrEnum):
    COMPATIBLE = "COMPATIBLE_WITH"
    INCOMPATIBLE = "NOT_COMPATIBLE_WITH"
    RELAY = "SUPPORTS_RELAY"
    PROTOCOL = "USES_PROTOCOL"
    SPEC = "HAS_SPECIFICATION"
    ACCESSORY = "HAS_ACCESSORY"
    CERT = "HAS_CERTIFICATION"
    CONFIG = "HAS_CONFIGURATION"
    INCLUDES = "INCLUDES_PRODUCT"
    SUBJECT = "HAS_SUBJECT"
    OBJECT = "HAS_OBJECT"
    SUPPORT = "SUPPORTED_BY"
    SOURCE = "EXTRACTED_FROM"
    MENTION = "MENTIONED_IN"


class ExtractedSpecification(BaseModel):
    name: str = Field(min_length=1)
    original_value: str = Field(min_length=1)
    normalized_value: str
    numbers: list[float]
    units: list[str]


class ExtractedEntity(BaseModel):
    entity_type: EntityType
    canonical_id: str = Field(min_length=1)
    category: str
    original_values: list[str]
    descriptions: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(min_length=1)
    specification: ExtractedSpecification | None = None
    review_required: bool = False


class EvidenceReference(BaseModel):
    document_id: str
    evidence_id: str
    source_file: str
    page_number: PositiveInt
    table_number: PositiveInt | None
    row_index: PositiveInt | None
    excerpt: str = Field(min_length=1)
    method: Literal["table", "narrative", "gemini+rules"]

    @classmethod
    def from_chunk(cls, chunk: EvidenceChunk) -> "EvidenceReference":
        return cls(
            document_id=chunk.document_id,
            evidence_id=chunk.evidence_id,
            source_file=chunk.source_file,
            page_number=chunk.page_number,
            table_number=chunk.table_number,
            row_index=chunk.row_index,
            excerpt=chunk.text,
            method="table" if chunk.table_number else "narrative",
        )


class ExtractedRelationship(BaseModel):
    subject: str
    predicate: RelationshipType
    object: str
    qualifiers: dict[str, str] = Field(default_factory=dict)


class QualifiedFact(ExtractedRelationship):
    canonical_id: str
    references: list[EvidenceReference] = Field(min_length=1)
    validation_status: Literal["verified"] = "verified"


class ExtractionConflict(BaseModel):
    reason: str
    identifiers: list[str]
    evidence_ids: list[str] = Field(min_length=1)
    status: Literal["unresolved"] = "unresolved"


class GraphPlan(BaseModel):
    document: DocumentMetadata
    chunks: list[EvidenceChunk]
    warnings: list[ExtractionWarning]
    entities: dict[str, ExtractedEntity] = Field(default_factory=dict)
    facts: dict[str, QualifiedFact] = Field(default_factory=dict)
    conflicts: list[ExtractionConflict] = Field(default_factory=list)
    duplicates: int = 0


class GraphBuildReport(BaseModel):
    document_id: str
    status: Literal["failed", "dry_run", "complete"] = "failed"
    evidence_processed: int = 0
    entities: int = 0
    relationships: int = 0
    duplicates_merged: int = 0
    validated_facts: int = 0
    rejected_facts: int = 0
    conflicts: list[ExtractionConflict] = Field(default_factory=list)
    warnings: list[ExtractionWarning] = Field(default_factory=list)
    nodes_by_label: dict[str, int] = Field(default_factory=dict)
    relationships_by_type: dict[str, int] = Field(default_factory=dict)
    extraction_seconds: float = 0
    database_seconds: float = 0
    model: str | None = None
    model_requests: int = 0
    cache_hits: int = 0
    model_confirmations: int = 0
    failures: dict[str, str] = Field(default_factory=dict)
    proposals: list[dict[str, str]] = Field(default_factory=list)
    evidence_status: dict[str, str] = Field(default_factory=dict)
