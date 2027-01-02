"""Restore the verified V1 projection into V2 without calling Gemini."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ROOT, get_settings
from app.extraction.pipeline import load_plan
from app.graph.builder import atomic_write, select_document
from app.graph.connection import Neo4jConnection
from app.graph.models import GraphBuildReport, GraphPlan
from app.graph.repository import GraphRepository, Projection
from app.graph.reader import load_graph


def prepare():
    settings = get_settings()
    settings.require_v2()
    source = load_plan(select_document(settings, None))
    doc = source.document.document_id
    old = ROOT / "data" / "graph" / doc
    target = settings.data_dir / "graph" / doc
    plan = GraphPlan.model_validate_json((old / "plan.json").read_bytes())
    report = GraphBuildReport.model_validate_json((old / "build_report.json").read_bytes())
    if (plan.document != source.document or plan.chunks != source.chunks
            or plan.warnings != source.warnings or report.status != "complete"
            or report.document_id != doc or report.failures
            or report.validated_facts != len(plan.facts)
            or report.entities != len(plan.entities)
            or report.evidence_processed != len(plan.chunks)):
        raise ValueError("Verified plan and source disagree")
    projection = Projection(plan)
    if projection.counts() != (report.nodes_by_label, report.relationships_by_type):
        raise ValueError("Graph counts disagree")
    connection = Neo4jConnection(settings)
    try:
        GraphRepository(connection).save(projection)
    finally:
        connection.close()
    atomic_write(target / "plan.json", plan.model_dump_json(indent=2))
    atomic_write(target / "build_report.json", report.model_dump_json(indent=2))
    live = load_graph(settings, source)
    if live.facts != plan.facts or live.entities != plan.entities:
        raise ValueError("Live graph differs from verified plan")
    print("Verified", len(live.facts), "facts,", len(projection.nodes), "nodes and",
          len(projection.edges), "relationships. No extraction calls.")


if __name__ == "__main__":
    prepare()
