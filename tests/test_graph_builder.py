import os
from pathlib import Path
from unittest.mock import patch

import pytest

from app.config import Settings
from app.extraction.pipeline import load_plan, extract
from app.graph.builder import build_graph, select_document
from app.graph.connection import Neo4jConnection
from app.graph.models import GraphBuildReport, GraphPlan, RelationshipType as R
from app.graph.repository import Projection, verify_projection
from app.ingestion.pipeline import ingest_pdf
from tests.pdf_fixtures import sample_pdf


def test_dry_run_and_bad_hash(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    inp = sample_pdf(tmp_path / "fixture.pdf")
    result = ingest_pdf(inp, tmp_path / "processed")
    directory = select_document(settings, result.document_id)
    with patch("app.graph.builder.Neo4jConnection") as db:
        report = build_graph(settings, directory, dry_run=True, gemini=False)
        assert report.status == "dry_run"
        assert report.validated_facts >= 3
        (directory / "chunks.json").write_text("[]")
        failed = build_graph(settings, directory, dry_run=False, gemini=False)
        assert failed.status == "failed" and "input" in failed.failures
        db.assert_not_called()


def test_failed_build_has_no_completion_marker(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    ingest_pdf(sample_pdf(tmp_path / "fixture.pdf"), tmp_path / "processed")
    with (
        patch("app.graph.builder.Neo4jConnection") as db,
        patch(
            "app.graph.builder.GraphRepository.save",
            side_effect=RuntimeError("private context"),
        ),
    ):
        report = build_graph(
            settings, select_document(settings, None), dry_run=False, gemini=False
        )
    assert report.status == "failed" and "database" in report.failures
    stored = (tmp_path / "graph" / report.document_id / "build_report.json").read_text()
    assert "private context" not in stored
    assert GraphBuildReport.model_validate_json(stored).status == "failed"
    db.return_value.close.assert_called_once()


def actual_plan() -> GraphPlan:
    plan = load_plan(select_document(Settings(), None))
    extract(plan, GraphBuildReport(document_id=plan.document.document_id))
    return plan


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_PDF_TESTS") != "1", reason="private ingestion artifacts"
)
def test_actual_datasheet_graph() -> None:
    plan = actual_plan()
    Projection(plan)
    assert len(plan.chunks) == 64
    assert plan.conflicts[0].identifiers == ["2098-9739", "2098-9737"]
    triples = {(f.subject, f.predicate, f.object): f for f in plan.facts.values()}
    for base, relay, power in [
        ("4098-9791", "2098-9737", "requires separate 24 VDC"),
        ("4098-9780", "4098-9860", "no separate power required"),
    ]:
        assert (base, R.RELAY, relay) in triples
        negative = triples[base, R.INCOMPATIBLE, "2120 CDT"]
        assert {r.page_number for r in negative.references} == {2, 4}
        (cfg,) = [
            owner
            for owner, rel, obj in triples
            if rel == R.INCLUDES
            and obj == base
            and (owner, R.INCLUDES, relay) in triples
        ]
        assert any(
            f.subject == cfg
            and f.predicate == R.SPEC
            and plan.entities[f.object].specification.original_value == power
            for f in plan.facts.values()
        )
    assert ("4098-9734", R.PROTOCOL, "MAPNET II") not in triples
    restriction = triples["4098-9734", R.PROTOCOL, "IDNet"]
    assert "only compatible" in restriction.qualifiers["restriction"]
    assert {
        f.object for f in plan.facts.values() if f.qualifiers.get("protocol") == "IDNet"
    } == {"4100ES", "4010ES", "4007ES"}

    def specs(name: str):
        return [
            (f, plan.entities[f.object].specification)
            for f in plan.facts.values()
            if f.predicate == R.SPEC
            and plan.entities[f.object].specification.name == name
        ]

    ((fact, point),) = specs("Additional set point")
    assert fact.subject == "4098-9734" and point.numbers == [190, 88]
    assert fact.references[0].page_number == 3
    ((humidity, value),) = specs("Humidity range")
    assert value.numbers == [10, 95] and humidity.references[0].page_number == 5
    ((transmission, interval),) = specs("Transmission interval")
    assert interval.numbers == [4] and transmission.references[0].page_number == 2
    ((temperature, operating),) = specs(
        "Operating temperature range with 4098-9734 Heat Sensor"
    )
    assert (temperature.subject, R.INCLUDES, "4098-9734") in triples
    assert (temperature.subject, R.INCLUDES, "4098-9733") not in triples
    assert operating.numbers == [32, 150, 0, 66]


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_GRAPH_TESTS") != "1", reason="requires built local graph"
)
def test_stored_graph_matches_artifacts() -> None:
    projection = Projection(actual_plan())
    db = Neo4jConnection(Settings())
    try:
        with db.session() as session:
            assert (
                session.execute_read(verify_projection, projection)
                == projection.counts()
            )
            paths = session.run(
                """
                MATCH (sensor:TrueAlarm:Product {canonical_id:$sku})-[:COMPATIBLE_WITH]->
                  (base:Product)-[:SUPPORTS_RELAY]->(r:Product {category:'SupervisedRelay'})
                RETURN base.canonical_id,r.canonical_id
            """,
                sku="4098-9734",
            ).values()
            assert sorted(paths) == [
                ["4098-9780", "4098-9860"],
                ["4098-9791", "2098-9737"],
            ]
    finally:
        db.close()
