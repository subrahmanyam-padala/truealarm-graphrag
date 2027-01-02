"""Offline frontend tests with no live API, database, model, or private PDF."""

from hashlib import sha256
from unittest.mock import Mock

import httpx
import pymupdf
import pytest
from streamlit.testing.v1 import AppTest

from app.config import Settings
from app.qa.models import AnswerResponse, AnswerStatus, Citation
from app.retrieval.models import GraphPath
from app.schemas import Subgraph
from tests.graph_fixtures import example
from ui.api_client import ApiError, Client
from ui.assistant import deduplicate, location
from ui.graph_view import figure, filtered, path_html, steps
from ui.sources import preview
from ui.state import queue, reset, submit
from ui.views import metrics


def answer(status="insufficient_evidence", question="Question", mode="hybrid"):
    values = dict(question=question, status=status, retrieval_mode=mode, answer="Source response",
                  validation="abstained")
    if status == "ambiguous":
        values.update(validation="passed", citations=[citation()],
                      claims=[dict(text="Source response", evidence_ids=["e1"])])
    return AnswerResponse(**values)


def citation():
    return Citation(evidence_id="e1", document_id="doc_a", source_file="test.pdf",
                    page_number=2, table_number=None, row_index=None)


def client(handler):
    return Client(Settings(backend_base_url="http://localhost:9000"), httpx.MockTransport(handler))


def test_api_success():
    def handler(request):
        assert request.url.path == "/ask" and request.url.port == 9000
        return httpx.Response(200, json=answer().model_dump(mode="json"))
    assert client(handler).ask("Question", "hybrid").status == "insufficient_evidence"


def test_api_degraded_health_and_provider_error():
    health = {"status":"degraded", "neo4j":"unavailable", "source_ready":True,
              "vector_index_ready":False, "embedding_ready":True, "graph_ready":False,
              "gemini_configured":True, "gemini_model":None, "gemini_model_confirmed":False,
              "gemini_generation_verified":False, "gemini_last_error":"gemini_timeout", "qa_ready":False}
    api = client(lambda request: httpx.Response(503, json=health))
    assert api.health().neo4j == "unavailable"
    failure = answer().model_copy(update={"status":AnswerStatus.FAILED, "validation":"failed",
                                          "error_code":"gemini_rate_limited"})
    api = client(lambda request: httpx.Response(503, json=failure.model_dump(mode="json")))
    assert api.ask("Question", "hybrid").error_code == "gemini_rate_limited"


def test_development_metrics_exclude_held_out_and_missing_values():
    group = {"cases":[{"tags":["dev"], "ms":4, "hit":1}, {"tags":["dev"], "ms":8},
                      {"tags":[], "ms":200, "hit":0}]}
    result = metrics(group, "development")
    assert result == {"n":2, "median_ms":6, "p95_ms":8, "hit":1}


@pytest.mark.parametrize("response,match", [
    (httpx.Response(429), "limit"),
    (httpx.Response(503, json={"detail": "gemini_rate_limited"}), "limit"),
    (httpx.Response(503, json={"detail": "graph_unavailable_or_stale"}), "Neo4j"),
    (httpx.Response(200, content=b"{"), "invalid"),
    (httpx.Response(200, json={"status": "answered"}), "invalid"),
    (httpx.Response(200, json={**answer().model_dump(), "status":"answered"}), "invalid"),
])
def test_bad_responses(response, match):
    handler = Mock(return_value=response)
    with pytest.raises(ApiError, match=match):
        client(handler).ask("Question", "hybrid")
    assert handler.call_count == 1


def test_retrieval_lab_uses_only_retrieve(monkeypatch):
    monkeypatch.setattr("ui.api_client.Client.health", Mock(side_effect=ApiError("Offline")))
    ask = Mock()
    retrieve = Mock(side_effect=ApiError("Unavailable"))
    monkeypatch.setattr("ui.api_client.Client.ask", ask)
    monkeypatch.setattr("ui.api_client.Client.retrieve", retrieve)
    app = AppTest.from_file("../ui/streamlit_app.py", default_timeout=15).run()
    app.radio[0].set_value("Retrieval Lab").run()
    next(button for button in app.button if button.label == "Compare retrieval modes").click().run()
    app.run()
    assert not app.exception
    assert {call.args[1] for call in retrieve.call_args_list} == {"hybrid","keyword","graph","vector"}
    assert retrieve.call_count == 4
    ask.assert_not_called()


@pytest.mark.parametrize("error,match", [(httpx.ConnectError("private"), "unavailable"),
                                        (httpx.ReadTimeout("private"), "timed out")])
def test_connection_failure(error, match):
    with pytest.raises(ApiError, match=match) as exc:
        client(Mock(side_effect=error)).health()
    assert "private" not in str(exc.value)


def test_chat_state():
    state = {}
    reset(state)
    api = Mock()
    api.ask.side_effect = [answer(mode="graph"), ApiError("offline")]
    queue(state, " Question ", "graph")
    queue(state, "Ignored", "vector")
    submit(state, api)
    submit(state, api)
    api.ask.assert_called_once_with("Question", "graph")
    queue(state, "Other", "keyword")
    submit(state, api)
    assert len(state["history"]) == 2 and state["history"][1].error == "offline"
    reset(state)
    assert not state["history"] and state["chat_id"] == 2
    queue(state, " ", "hybrid")
    assert "notice" in state and "pending" not in state


def test_citation_order_and_missing_metadata():
    first = citation()
    second = first.model_copy(update={"evidence_id":"e2","table_number":3,"row_index":5})
    assert list(deduplicate([first, second, first])) == [first, second]
    assert location(first) == "Page 2"
    assert location(second) == "Page 2 · Table 3 · Row 5"


def test_multihop_direction_and_escape():
    path = GraphPath(nodes=["<a>", "b", "c"], predicates=["COMPATIBLE_WITH","SUPPORTS_RELAY"],
                     fact_ids=["f1","f2"], evidence_ids=[["e1"],["e2"]])
    assert [(a,b) for a,_,b,_,_ in steps(path)] == [("<a>","b"), ("b","c")]
    html = path_html(path, {})
    assert "<a>" not in html and html.index("&lt;a&gt;") < html.index("SUPPORTS_RELAY")
    assert html.count("path-edge") == 2


def test_graph_conversion():
    graph = Subgraph.model_validate({"nodes":[
        {"canonical_id":v, "entity_type":"Product", "category":"SensorBase",
         "original_values":[v], "review_required":False} for v in ("a","b")],
        "edges":[{"subject":"a","object":"b","predicate":"NOT_COMPATIBLE_WITH","subject_scope":"a",
                  "object_label":"b","fact_id":"f","evidence_ids":["e"]}]})
    nodes, edges = filtered(graph, ["Product"], ["NOT_COMPATIBLE_WITH"])
    line = figure(nodes, edges, "a").layout.annotations[0]
    assert (line.ax, line.ay) == (0, 0) and (line.x, line.y) == (1, 0)
    assert line.arrowcolor == "#ef646c"
    assert filtered(graph, ["ControlUnit"], ["NOT_COMPATIBLE_WITH"]) == ({}, [])


def test_pdf_restricts_access(tmp_path):
    path = tmp_path / "test.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    doc = example().document.model_copy(update={"sha256":sha256(path.read_bytes()).hexdigest()})
    settings = Settings(pdf_path=path)
    assert preview(settings, doc, 1).startswith(b"\x89PNG")
    with pytest.raises(ValueError):
        preview(settings, doc, 2)
    with pytest.raises(ValueError):
        preview(settings, doc.model_copy(update={"filename":"../other.pdf"}), 1)
    with pytest.raises(ValueError):
        preview(settings, doc.model_copy(update={"sha256":"a"*64}), 1)


@pytest.mark.parametrize("status", ["ambiguous","insufficient_evidence"])
def test_streamlit_smoke(monkeypatch, status):
    monkeypatch.setattr("ui.api_client.Client.health", Mock(side_effect=ApiError("Backend unavailable")))
    ask = Mock(return_value=answer(status, mode="keyword"))
    monkeypatch.setattr("ui.api_client.Client.ask", ask)
    app = AppTest.from_file("../ui/streamlit_app.py", default_timeout=15).run()
    assert not app.exception and "Backend unavailable" in app.error[0].value
    assert app.selectbox[0].value == "hybrid"
    app.selectbox[0].select("keyword").run()
    app.chat_input[0].set_value("Question").run()
    assert not app.exception and len(app.chat_message) == 2
    assert any("Source response" in item.value for item in app.text)
    app.run()
    ask.assert_called_once_with("Question", "keyword")
    next(button for button in app.button if button.label == "New chat").click().run()
    assert not app.chat_message and not app.exception
