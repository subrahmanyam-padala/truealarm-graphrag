"""Self-contained source records, with no private data or external services."""

from app.graph.models import GraphPlan
from app.ingestion.models import DocumentMetadata, EvidenceChunk, ExtractionWarning
from app.extraction.rule_extractor import Rules


def chunk(
    text: str,
    index: int = 1,
    values: dict | None = None,
    title: str = "Test chart",
    notes: list[str] | None = None,
) -> EvidenceChunk:
    if values:
        text = "\n".join(
            [
                f"Table {index}: {title}",
                *(f"{k}: {v}" for k, v in values.items()),
                *(notes or []),
            ]
        )
    return EvidenceChunk(
        document_id="doc_fixture",
        evidence_id=f"e{index}",
        source_file="test.pdf",
        page_number=1,
        section="Test",
        table_number=index if values else None,
        row_index=1 if values else None,
        content_type="table_row" if values else "narrative",
        text=text,
        metadata={"values": values, "title": title, "notes": notes or []},
        bounding_boxes=[(1, 2, 3, 4)],
    )


def example(
    *chunks: EvidenceChunk, warnings: list[ExtractionWarning] | None = None
) -> GraphPlan:
    if not chunks:
        chunks = (
            chunk("1000-1111 sensor provides an additional 90°F (32°C) set point."),
        )
    plan = GraphPlan(
        document=DocumentMetadata(
            document_id="doc_fixture",
            sha256="a" * 64,
            filename="test.pdf",
            page_count=1,
            title="Example",
            revision=None,
            revision_date=None,
            pdf_metadata={},
        ),
        chunks=list(chunks),
        warnings=warnings or [],
    )
    Rules(plan).extract()
    return plan
