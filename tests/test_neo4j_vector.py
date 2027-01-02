"""Synthetic checks and opt-in readback on the dedicated V2 database."""
import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from pydantic import ValidationError
from neo4j.exceptions import ServiceUnavailable

from app.config import ROOT, Settings, get_settings
from app.graph.repository import Projection, verify_projection
from app.graph.reader import load_graph
from app.extraction.pipeline import load_plan
from app.graph.builder import select_document
from app.graph.connection import Neo4jConnection
from app.graph.models import GraphPlan
from app.retrieval.neo4j_vector import NAME, Neo4jVectorIndex, check_index, checked_vector
from app.retrieval.models import RetrievalRequest
from app.retrieval.pipeline import RetrievalEngine
from tests.graph_fixtures import example, chunk


def unit():
    return np.eye(1, 384, dtype=np.float32)[0]


@pytest.mark.parametrize("bad", [np.ones(383), np.ones(385), np.zeros(384),
                                  np.full(384, np.nan), np.full(384, np.inf),
                                  np.full(384, "1"), np.ones((1, 384))])
def test_bad_vector(bad):
    with pytest.raises(ValueError):
        checked_vector(bad)


def test_configuration():
    assert Settings().vector_backend == "neo4j"
    with pytest.raises(ValidationError):
        Settings(vector_backend="unknown")
    with pytest.raises(ValueError):
        Settings().require_v2()
    with pytest.raises(ValueError):
        Settings(neo4j_uri="bolt://127.0.0.1:7688", data_dir=ROOT/"data").require_v2()


def config():
    return dict(type="VECTOR", entityType="NODE", labelsOrTypes=["Evidence"],
                properties=["embedding"], state="ONLINE", populationPercent=100,
                options={"indexConfig": {"vector.dimensions": 384,
                                         "vector.similarity_function": "COSINE"}})


@pytest.mark.parametrize("change", [dict(state="POPULATING"), dict(type="RANGE"),
                                   dict(properties=["other"]), dict(labelsOrTypes=["Product"]),
                                   dict(options={"indexConfig": {"vector.dimensions": 128}})])
def test_unusable_index(change):
    check_index(config())
    with pytest.raises(RuntimeError):
        check_index({**config(), **change})
    with pytest.raises(RuntimeError):
        check_index(None)


@pytest.fixture
def index():
    encoder = SimpleNamespace(dimensions=384, identity=dict(model="test", revision="r", input_version=1))
    connection = MagicMock()
    session = connection.session.return_value.__enter__.return_value
    session.run.return_value.single.return_value = config()
    return Neo4jVectorIndex(Settings(), example(), encoder, connection)


def test_duplicates(index):
    source = example(chunk("test"), chunk("test"))
    with pytest.raises(ValueError):
        Neo4jVectorIndex(Settings(), source, index.encoder)


def test_query_and_result(index):
    session = index.connection.session.return_value.__enter__.return_value
    with pytest.raises(ValueError):
        index.search_vector(np.zeros(384), 1)
    session.run.assert_not_called()
    session.run.return_value.data.return_value = []
    assert index.search_vector(unit(), 1) == {}
    c = index.chunks["e1"]
    row = dict(id="e1", canonical="e1", doc=index.doc, revision="r", text=c.text,
               page=c.page_number, tab=c.table_number, row=c.row_index, filename=c.source_file,
               fingerprint=index.hashes["e1"], score=.75)
    session.run.return_value.data.return_value = [row]
    assert index.search_vector(unit(), 1) == {"e1": .5}
    query, params = session.run.call_args
    assert "$vector" in str(query[0]) and params["name"] == NAME and params["k"] == 1
    assert params["candidates"] == index.settings.vector_top_k
    assert params["vector"] == unit().tolist()
    for change in (dict(page=2), dict(doc="other"), dict(fingerprint="bad"), dict(score=2)):
        session.run.return_value.data.return_value = [{**row, **change}]
        with pytest.raises(ValueError):
            index.search_vector(unit(), 1)


def test_database_failure(index):
    index.connection.session.side_effect = ServiceUnavailable("private")
    with pytest.raises(RuntimeError, match="Neo4j vector operation failed"):
        index.search_vector(unit(), 2)
    engine = RetrievalEngine(Settings(), example(), index)
    result = engine.retrieve(RetrievalRequest(query="sensor", mode="vector"), query_vector=unit())
    assert result.status == "retrieval_failed" and not result.evidence


def test_association(index):
    tx = MagicMock()
    props = index._expected()["e1"]
    tx.run.return_value = [dict(valid=True, props={**props, "text": "different"})]
    with pytest.raises(ValueError, match="provenance"):
        index._inventory(tx, index._expected(), False)
    tx.run.return_value = [dict(valid=True, props=props)]
    with pytest.raises(ValueError, match="coverage"):
        index._inventory(tx, index._expected(), True)


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_V2_TESTS") != "1", reason="dedicated V2 database required")
def test_native_migration_and_graph():
    settings = get_settings()
    settings.require_v2()
    source = load_plan(select_document(settings, None))
    plan = GraphPlan.model_validate_json(
        (settings.data_dir / "graph" / source.document.document_id / "plan.json").read_bytes())
    db = Neo4jConnection(settings)
    try:
        assert db.verify_connectivity()
        from app.retrieval.embeddings import Encoder
        index = Neo4jVectorIndex(settings, source, Encoder(settings), db)
        first = index.migrate(plan)
        second = index.migrate(plan)
        assert first["ready"] and second["skipped"] == len(source.chunks)
        assert second["migrated"] == second["regenerated"] == 0
        vectors = index.inspect()
        assert len(vectors) == len(source.chunks) == 64
        for key, vector in vectors.items():
            assert vector.shape == (384,)
            assert next(iter(index.search_vector(vector, 1))) == key
        assert len(index.search("supervised relay", 5)) == 5
        live = load_graph(settings, source)
        assert live.facts == plan.facts and live.entities == plan.entities
        projection = Projection(plan)
        with db.session() as session:
            assert session.execute_read(verify_projection, projection) == projection.counts()
    finally:
        db.close()


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_V2_TESTS") != "1", reason="running V2 API required")
def test_v2_http():
    import httpx
    settings = get_settings()
    settings.require_v2()
    with httpx.Client(base_url=settings.backend_url, trust_env=False, timeout=30) as client:
        health = client.get("/health").raise_for_status().json()
        assert health["vector_backend"] == "neo4j" and health["vector_index_ready"]
        assert health["embedding_dimensions"] == 384 and health["embedded_evidence_count"] == 64
        assert health["graph_ready"] and health["retrieval_ready"]
        assert client.get("/docs").status_code == 200
        assert client.get("/graph", params={"sku":"4098-9791"}).json()["edges"]
        for mode in ("vector", "keyword", "graph", "hybrid"):
            body = dict(mode=mode, top_k=5, query="Which supervised relay is supported by 4098-9791?")
            result = client.post("/retrieve", json=body).raise_for_status().json()
            assert result["status"] == "evidence_found" and 0 < len(result["evidence"]) <= 5
            assert all(e["page_number"] and e["evidence_id"] for e in result["evidence"])
            if mode in ("graph","hybrid"):
                assert result["graph_paths"]
        response = client.post("/ask", json={"question":"What is the price of 4098-9714?"})
        assert response.raise_for_status().json()["status"] == "insufficient_evidence"
