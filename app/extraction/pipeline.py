"""Integrity checks, deterministic extraction and Gemini proposal review."""

from hashlib import sha256
from pathlib import Path

from pydantic import TypeAdapter

from app.graph.models import GraphBuildReport, GraphPlan, RelationshipType as R
from app.ingestion.models import (
    DocumentMetadata,
    EvidenceChunk,
    ExtractedTable,
    IngestionManifest,
)

from .gemini_client import ExtractionError, GeminiClient
from .normalizer import clean, skus
from .prompts import Proposal
from .rule_extractor import Rules


def load_plan(directory: Path) -> GraphPlan:
    manifest = IngestionManifest.model_validate_json(
        (directory / "manifest.json").read_bytes()
    )
    files = {}
    for name in (
        "metadata.json",
        "chunks.json",
        "tables.json",
        "pages.json",
        "full_text.txt",
        "extraction_report.json",
    ):
        data = (directory / name).read_bytes()
        if sha256(data).hexdigest() != manifest.artifact_sha256.get(name):
            raise ValueError(f"Ingestion artifact integrity failure: {name}")
        files[name] = data
    doc = DocumentMetadata.model_validate_json(files["metadata.json"])
    chunks = TypeAdapter(list[EvidenceChunk]).validate_json(files["chunks.json"])
    tables = TypeAdapter(list[ExtractedTable]).validate_json(files["tables.json"])
    stats = manifest.statistics
    if (
        doc.document_id != manifest.document_id
        or doc.sha256 != manifest.sha256
        or doc.document_id != "doc_" + doc.sha256
        or doc.page_count != stats.pages
        or len(tables) != stats.tables
        or len(chunks) != stats.narrative_chunks + stats.table_row_chunks
        or len({c.evidence_id for c in chunks}) != len(chunks)
    ):
        raise ValueError("Inconsistent document or evidence counts")
    rows = {(t.table_number, r.row_index): (t, r) for t in tables for r in t.rows}
    for chunk in chunks:
        if (
            chunk.document_id != doc.document_id
            or chunk.source_file != doc.filename
            or chunk.page_number > doc.page_count
        ):
            raise ValueError("Evidence outside document")
        if chunk.table_number:
            pair = rows.pop((chunk.table_number, chunk.row_index), None)
            if not pair:
                raise ValueError("Missing or duplicate table reference")
            table, row = pair
            expected_text = "\n".join(
                [
                    f"Table {table.table_number}: {table.title}",
                    *(f"{header}: {row.values[header]}" for header in table.headers),
                    *row.notes,
                ]
            )
            if (
                chunk.text != expected_text
                or chunk.metadata.get("values") != row.values
                or chunk.metadata.get("notes") != row.notes
                or chunk.metadata.get("title") != table.title
                or chunk.page_number != row.page_number
            ):
                raise ValueError("Untrusted table context")
            locator = f"{chunk.page_number}/t/{chunk.table_number}/{chunk.row_index}"
        else:
            locator = f"{chunk.page_number}/n/{chunk.metadata.get('page_chunk_index')}"
        digest = sha256(
            f"{doc.document_id}\0{locator}\0{chunk.text}".encode()
        ).hexdigest()
        if chunk.evidence_id != "ev_" + digest:
            raise ValueError("Evidence identifier mismatch")
    if rows or not chunks:
        raise ValueError("Incomplete evidence set")
    return GraphPlan(document=doc, chunks=chunks, warnings=manifest.warnings)


def review(plan: GraphPlan, chunk: EvidenceChunk, proposal: Proposal) -> str:
    """No model-generated assertion can grant itself verified status."""
    quote = clean(proposal.quote)
    subject, target = clean(proposal.subject), clean(proposal.object)
    if (
        not quote
        or not target
        or subject not in skus(quote)
        or target not in quote
        or quote not in clean(chunk.text)
        or subject not in plan.entities
        or plan.entities[subject].review_required
    ):
        return "rejected"
    for fact in plan.facts.values():
        if fact.subject != subject or fact.predicate != proposal.predicate:
            continue
        obj = plan.entities[fact.object]
        if fact.predicate == R.SPEC:
            spec = obj.specification
            if (
                not spec
                or clean(spec.original_value) != target
                or (spec.name.casefold() != clean(proposal.property_name).casefold())
            ):
                continue
        elif target != obj.canonical_id:
            continue
        for ref in fact.references:
            if ref.evidence_id == chunk.evidence_id:
                ref.method = "gemini+rules"
                return "corroborated"
    return "needs_review"


def enrich(plan: GraphPlan, report: GraphBuildReport, client: GeminiClient) -> None:
    """Send only SKU-bearing narrative sections with substantive technical detail."""
    selected = [
        c
        for c in plan.chunks
        if c.content_type == "narrative"
        and skus(c.text)
        and len(c.text) > 80
        and not c.text.startswith("*")
    ]
    report.model = client.model
    for start in range(0, len(selected), 3):
        batch = selected[start : start + 3]
        try:
            responses = client.extract([c.text for c in batch])
        except ExtractionError as exc:
            for chunk in batch:
                report.failures[chunk.evidence_id] = str(exc)
                report.evidence_status[chunk.evidence_id] = "rules_only_model_failed"
            continue
        for chunk in batch:
            report.evidence_status[chunk.evidence_id] = "rules_and_model"
            for item in responses[chunk.text]:
                status = review(plan, chunk, item)
                report.proposals.append(
                    {
                        **item.model_dump(),
                        "evidence_id": chunk.evidence_id,
                        "status": status,
                    }
                )
                report.rejected_facts += int(status == "rejected")
                report.model_confirmations += int(status == "corroborated")
    report.model_requests = client.requests
    report.cache_hits = client.hits


def extract(plan: GraphPlan, report: GraphBuildReport) -> None:
    Rules(plan).extract()
    report.evidence_processed = len(plan.chunks)
    report.evidence_status = {c.evidence_id: "rules_checked" for c in plan.chunks}
    report.conflicts = plan.conflicts
    report.warnings = plan.warnings
    report.entities = len(plan.entities)
    report.duplicates_merged = plan.duplicates
    report.relationships = len(plan.facts)
