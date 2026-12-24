import pytest
from pydantic import ValidationError

from app.config import Settings
from app.retrieval.keyword_search import KeywordSearch, tokens
from app.retrieval.query_analyzer import analyze
from app.retrieval.models import RetrievalRequest
from tests.graph_fixtures import chunk


@pytest.mark.parametrize(
    ("query", "intent"),
    [
        ("What is 1234-1000?", "PRODUCT_LOOKUP"),
        ("Which relay is supported by 1234-1000?", "COMPATIBILITY"),
        ("Is 1234-1000 compatible with 2120 CDT?", "INCOMPATIBILITY"),
        ("What is the humidity range?", "SPECIFICATION"),
        (
            "Which relays are reachable through compatible bases for 1234-1000?",
            "MULTI_HOP",
        ),
        ("Compare the power requirements", "COMPARISON"),
        ("Tell me about analog sensing", "GENERAL_INFORMATION"),
        ("What is the price?", "UNKNOWN"),
    ],
)
def test_intent(query, intent):
    assert analyze(query).intent == intent


def test_aliases_and_distinct_variants():
    q = analyze(
        "4098 – 9714-IND, 4098-9714, 2098-9739, 2098-9737 on 4100 ES with id net or MapNet 2"
    )
    assert q.products == ["4098-9714-IND", "4098-9714", "2098-9739", "2098-9737"]
    assert q.protocols == ["IDNet", "MAPNET II"] and q.controls == ["4100ES"]
    assert analyze("2120 TrueAlarm CDTs").controls == ["2120 CDT"]


def test_technical_tokens_and_keyword_rank():
    assert tokens("4098-9734 2098-9737 4100ES IDNet 190°F 24 VDC") == [
        "4098-9734",
        "2098-9737",
        "4100es",
        "idnet",
        "190°f",
        "24vdc",
    ]
    search = KeywordSearch(
        [chunk("1000-0001-IND coil voltage 24 VDC"), chunk("1000-0001 alarm 18 VDC", 2)]
    )
    assert list(search.search("1000-0001", 4)) == ["e2"]
    assert list(search.search("24VDC", 4)) == ["e1"]
    assert search.search("missing", 2) == {}


def test_limits():
    for kwargs in (
        {"graph_max_hops": 3},
        {"final_top_k": 0},
        {"embedding_batch_size": 0},
        {"rrf_k": 0},
    ):
        with pytest.raises(ValidationError):
            Settings(**kwargs)
    with pytest.raises(ValidationError):
        RetrievalRequest(query="   ")
