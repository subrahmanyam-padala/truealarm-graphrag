"""Configuration paths and comparison claims on synthetic, unrelated SKUs."""
import json

import pytest

from app.config import Settings
from app.graph.models import RelationshipType as R
from app.qa.answer_validator import validate
from app.qa.grounding import prepare
from app.qa.models import Draft, InvalidDraft
from app.retrieval.graph_retriever import GraphRetriever
from app.retrieval.models import RetrievalRequest
from app.retrieval.pipeline import RetrievalEngine
from tests.graph_fixtures import chunk, example


@pytest.fixture
def plan():
    return example(
        chunk("Supervised relay bases not compatible with 9000 CDT:\n\n"
              "• 2000-0001, four-wire sensor base, use with 3000-0001 relay, requires separate 12 VDC\n\n"
              "• 2000-0002, two-wire sensor base, use with 3000-0002 relay, no separate power required\n\n"
              "• 2000-0001 and 3000-0003 unsupervised relay, requires separate 24 VDC"),
        chunk("", 2, {"Specification": "Externally supplied relay coil voltage",
                      "Rating": "10 VDC to 14 VDC, nominal 12 VDC"},
              title="2000-0001 Base with supervised remote relay 3000-0001"),
        chunk("", 3, {"Specification": "Power", "Rating": "Supplied from communications"},
              title="2000-0002 Base with supervised remote relay 3000-0002"),
        chunk("", 4, {"Specification": "Externally supplied relay coil voltage", "Rating": "24 VDC"},
              title="3000-0003 Unsupervised relay, requirements for bases 2000-0001"),
    )


@pytest.mark.parametrize("mode", ["graph", "keyword"])
@pytest.mark.parametrize("question", [
    "Compare power for the supervised relay configurations.",
    "Compare the separate power supply for 2000-0001 with 3000-0001 and 2000-0002 with 3000-0002.",
])
def test_distinct_scopes(plan, mode, question):
    engine = RetrievalEngine(Settings(), plan, graph=GraphRetriever(plan) if mode == "graph" else None)
    result = engine.retrieve(RetrievalRequest(query=question, mode=mode))
    g = prepare(engine, result)
    assert len(g.required) == len(g.options) == 2
    assert not result.graph_paths if mode == "keyword" else len(result.graph_paths) == 4
    draft = Draft(status="answered", claims=[
        dict(key=k, text=o.wordings[0], sources=g.sources(o)) for k, o in g.options.items()
    ])
    claims, citations, _, _ = validate(draft, g)
    assert {c.evidence_id for c in citations} == {"e1", "e2", "e3"}
    text = " ".join(c.text for c in claims)
    assert "3000-0003" not in text and "24 VDC" not in text
    assert text.count("2000-0001") == text.count("2000-0002") == 1
    assert "nominal 12 VDC" in text and "communications" in text
    with pytest.raises(InvalidDraft):
        validate(draft.model_copy(update={"claims": draft.claims[:1]}), g)
    draft.claims[0].sources.pop()
    with pytest.raises(InvalidDraft):
        validate(draft, g)


def test_missing_pair_abstains(plan):
    engine = RetrievalEngine(Settings(), plan, graph=GraphRetriever(plan))
    query = "Compare power for 2000-0001 with 3000-0003 and 2000-0002 with 3000-0002."
    for mode in ("keyword", "graph"):
        result = engine.retrieve(RetrievalRequest(query=query, mode=mode))
        assert prepare(engine, result) is None


def test_configuration_endpoint_and_hop_limit(plan):
    req = RetrievalRequest(query="Through the supervised relay configuration for 2000-0001, what coil voltage is specified?", mode="graph")
    engine = RetrievalEngine(Settings(), plan, graph=GraphRetriever(plan))
    result = engine.retrieve(req)
    (path,) = result.graph_paths
    assert path.predicates == [R.CONFIG, R.SPEC]
    assert path.fact_ids in json.loads(result.context)["observed_paths"]
    assert "nominal 12 VDC" in prepare(engine, result).options["C1"].wordings[0]
    limited = RetrievalEngine(Settings(graph_max_hops=1), plan, graph=engine.graph)
    assert limited.retrieve(req).status == "insufficient_evidence"
