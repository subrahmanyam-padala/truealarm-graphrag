"""Coordinate one build and record failures independently of database transactions."""

from pathlib import Path
from time import perf_counter
from uuid import uuid4

from app.config import Settings
from app.extraction.gemini_client import ExtractionError, GeminiClient
from app.extraction.pipeline import enrich, extract, load_plan

from .connection import Neo4jConnection
from .models import GraphBuildReport
from .repository import GraphRepository, Projection


def select_document(settings: Settings, requested: str | None) -> Path:
    root = settings.data_dir / "processed"
    if requested:
        path = Path(requested)
        if path.is_dir():
            return path
        if path.name == requested and (root / requested).is_dir():
            return root / requested
        raise ValueError("Unknown processed document")
    paths = sorted(p.parent for p in root.glob("doc_*/manifest.json"))
    if len(paths) != 1:
        raise ValueError("Use --document to select one processed document")
    return paths[0]


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f".{uuid4().hex}.tmp")
    temporary.write_text(content + "\n", encoding="utf-8")
    temporary.replace(path)


def build_graph(
    settings: Settings, source: Path, *, dry_run: bool, gemini: bool
) -> GraphBuildReport:
    root = settings.data_dir / "graph"
    report = GraphBuildReport(document_id="unvalidated")
    phase = "input"
    started = perf_counter()
    try:
        plan = load_plan(source)
        report.document_id = plan.document.document_id
        phase = "extraction"
        extract(plan, report)
        if gemini:
            phase = "gemini"
            client = GeminiClient(settings, root / "cache")
            try:
                enrich(plan, report, client)
            finally:
                client.close()
            if report.failures:
                return report
        phase = "validation"
        projection = Projection(plan)
        report.validated_facts = len(plan.facts)
        report.extraction_seconds = round(perf_counter() - started, 3)
        atomic_write(
            root / report.document_id / "plan.json", plan.model_dump_json(indent=2)
        )
        if dry_run:
            report.nodes_by_label, report.relationships_by_type = projection.counts()
            report.status = "dry_run"
        else:
            phase = "database"
            db_start = perf_counter()
            connection = Neo4jConnection(settings)
            try:
                if not connection.verify_connectivity():
                    report.failures[phase] = "Neo4j connectivity check failed"
                    return report
                counts = GraphRepository(connection).save(projection)
                report.nodes_by_label, report.relationships_by_type = counts
            finally:
                connection.close()
                report.database_seconds = round(perf_counter() - db_start, 3)
            report.status = "complete"
    except ExtractionError as exc:
        report.failures[phase] = str(exc)
    except Exception as exc:
        # Driver and SDK exceptions can carry connection strings or prompt text.
        report.failures[phase] = f"{type(exc).__name__} during {phase}"
    finally:
        if report.status == "failed" and not report.extraction_seconds:
            report.extraction_seconds = round(perf_counter() - started, 3)
        name = "dry_run.json" if dry_run else "build_report.json"
        atomic_write(root / report.document_id / name, report.model_dump_json(indent=2))
    return report
