"""Read-only browser resources. Request parameters never select filesystem paths."""
from hashlib import sha256
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, ValidationError

from app.config import ROOT
from app.graph.builder import select_document
from app.graph.models import GraphBuildReport
from app.ingestion.models import DocumentMetadata, ExtractionWarning, IngestionManifest
from app.qa.models import Citation, ServiceError
from app.retrieval.models import RetrievalMode
from app.runtime import unchanged

router = APIRouter()


class SourceRecord(Citation):
    section: str | None
    text: str
    content_type: Literal["narrative", "table_row"]


class DocumentView(BaseModel):
    document_id: str
    filename: str
    revision: str | None
    revision_date: str | None
    title: str | None
    page_count: int
    tables: int
    warnings: list[ExtractionWarning]
    evidence: list[SourceRecord]


class Benchmark(BaseModel):
    mode: RetrievalMode
    cases: int = Field(gt=0)
    recall: float = Field(ge=0, le=1)
    precision: float = Field(ge=0, le=1)
    numpy_ms: float = Field(ge=0)
    neo4j_ms: float = Field(ge=0)


class Overview(BaseModel):
    entities: int | None = None
    facts: int | None = None
    nodes: int | None = None
    relationships: int | None = None
    benchmark: list[Benchmark] = []


def source(request: Request):
    runtime = request.app.state.runtime
    if not runtime.engine or not unchanged(runtime.source_stamp):
        raise ServiceError("source_unavailable_or_stale")
    try:
        folder = select_document(runtime.settings, None)
        manifest = IngestionManifest.model_validate_json((folder / "manifest.json").read_bytes())
        doc = DocumentMetadata.model_validate_json((folder / "metadata.json").read_bytes())
    except (OSError, ValueError):
        raise ServiceError("source_unavailable_or_stale") from None
    if (folder.name != doc.document_id or doc.document_id != "doc_" + doc.sha256
            or doc.document_id != manifest.document_id or doc.sha256 != manifest.sha256
            or doc.filename != runtime.settings.pdf_path.name
            or any(c.document_id != doc.document_id for c in runtime.engine.chunks.values())):
        raise ServiceError("source_unavailable_or_stale")
    return runtime, doc, manifest


@router.get("/document")
def document(request: Request, response: Response) -> DocumentView:
    runtime, doc, manifest = source(request)
    response.headers["Cache-Control"] = "private, no-store"
    return DocumentView(**doc.model_dump(), tables=manifest.statistics.tables,
                        warnings=manifest.warnings,
                        evidence=[SourceRecord(**c.model_dump()) for c in runtime.engine.chunks.values()])


@router.get("/document/{document_id}/pdf", responses={200: {"content": {"application/pdf": {}}}})
def pdf(document_id: str, request: Request) -> Response:
    runtime, doc, _ = source(request)
    if doc.document_id != document_id:
        raise ServiceError("document_not_found", 404)
    try:
        raw = runtime.settings.pdf_path.read_bytes()
    except OSError:
        raise ServiceError("pdf_unavailable", 404) from None
    if not raw.startswith(b"%PDF-") or sha256(raw).hexdigest() != doc.sha256:
        raise ServiceError("pdf_integrity_failed", 409)
    return Response(raw, media_type="application/pdf", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
    })


def benchmark():
    import json
    path = ROOT / "evaluation/results/v2/comparison.json"
    try:
        metrics = json.loads(path.read_bytes())["metrics"]
        rows = []
        for mode in RetrievalMode:
            native = metrics[f"neo4j/{mode}/all"]
            exact = metrics[f"numpy/{mode}/all"]
            rows.append(Benchmark(mode=mode, cases=native["observed"],
                                  recall=native["recall"]["mean"], precision=native["precision"]["mean"],
                                  numpy_ms=exact["median_ms"], neo4j_ms=native["median_ms"]))
        return rows
    except (OSError, ValueError, TypeError, KeyError, ValidationError):
        return []


@router.get("/overview")
def overview(request: Request) -> Overview:
    runtime, doc, _ = source(request)
    result = Overview(benchmark=benchmark())
    if runtime.graph_ready():
        path = runtime.settings.data_dir / "graph" / doc.document_id / "build_report.json"
        try:
            report = GraphBuildReport.model_validate_json(path.read_bytes())
        except (ValueError, OSError):
            return result
        if report.document_id == doc.document_id and report.status == "complete":
            result.entities = report.entities
            result.facts = report.validated_facts
            result.nodes = sum(report.nodes_by_label.values())
            result.relationships = sum(report.relationships_by_type.values())
    return result
