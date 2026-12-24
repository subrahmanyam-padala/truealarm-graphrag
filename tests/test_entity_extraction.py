from app.graph.models import EntityType as E
from app.ingestion.models import ExtractionWarning
from tests.graph_fixtures import chunk, example


def test_deduplication_and_provenance() -> None:
    a, b = (
        chunk("1000-1111 sensor provides an additional 90°F (32°C) set point.", i)
        for i in (1, 2)
    )
    plan = example(a, b)
    assert len(plan.entities) == 2 and plan.duplicates == 2
    assert plan.entities["1000-1111"].entity_type == E.PRODUCT
    (fact,) = plan.facts.values()
    assert [r.evidence_id for r in fact.references] == ["e1", "e2"]
    assert fact.references[0].excerpt == a.text


def test_disputed_example_is_a_distinct_review_only_node() -> None:
    first = chunk(
        "Example 1 2098-9739", 1, {"Product": "Supervised relay", "SKU": "2098-9739"}
    )
    second = chunk(
        "2098-9737 4098-9791",
        2,
        {
            "Description": "Supervised relay",
            "SKU": "2098-9737",
            "Compatibility": "4098-9791 base",
        },
    )
    warning = ExtractionWarning(code="unconfirmed_example", message="Check 2098-9739")
    plan = example(first, second, warnings=[warning])
    assert plan.conflicts[0].identifiers == ["2098-9739", "2098-9737"]
    assert plan.entities["2098-9739"].review_required
    assert plan.entities["2098-9739"].evidence_ids == ["e1"]
    assert all("2098-9739" not in [f.subject, f.object] for f in plan.facts.values())
