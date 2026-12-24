from app.graph.models import RelationshipType as R, EntityType as E
from tests.graph_fixtures import chunk, example


def test_explicit_negative_and_no_transitivity() -> None:
    plan = example(
        chunk(
            "1000-0001",
            1,
            {
                "SKU": "1000-0001",
                "Description": "Heat sensor",
                "Compatibility": "Bases 2000-0001",
            },
        ),
        chunk(
            "2000-0001",
            2,
            {
                "SKU": "2000-0001 Note: NOT compatible with the 9000 CDT",
                "Description": "Sensor base",
                "Compatibility": "3000-0001 supervised relay",
            },
        ),
    )
    triples = {(f.subject, f.predicate, f.object) for f in plan.facts.values()}
    assert ("2000-0001", R.INCOMPATIBLE, "9000 CDT") in triples
    assert ("2000-0001", R.RELAY, "3000-0001") in triples
    assert ("1000-0001", R.COMPATIBLE, "2000-0001") in triples
    assert len(triples) == 3


def test_protocol_is_scoped_to_listed_panels() -> None:
    condition = "1000-0001 only compatible with IDNet on the 2100ES and 2300ES"
    plan = example(
        chunk(
            condition,
            1,
            {
                "SKU": "1000-0001",
                "Description": "Heat sensor",
                "Compatibility": "Bases 2000-0001",
            },
            notes=[condition],
        )
    )
    panels = [
        f
        for f in plan.facts.values()
        if plan.entities[f.object].entity_type == E.CONTROL
    ]
    assert {f.object for f in panels} == {"2100ES", "2300ES"}
    for f in panels:
        assert plan.entities[f.subject].entity_type == E.CONFIG
        assert f.qualifiers["protocol"] == "IDNet"
    assert all(
        f.qualifiers["restriction"] == condition
        for f in plan.facts.values()
        if f.predicate == R.COMPATIBLE
    )


def test_power_is_scoped_to_the_pair() -> None:
    title = "2000-0001 Base with supervised remote relay 3000-0001"
    plan = example(
        chunk(title, 1, {"Specification": "Power", "Rating": "12 VDC"}, title=title)
    )
    (spec,) = [f for f in plan.facts.values() if f.predicate == R.SPEC]
    assert plan.entities[spec.subject].entity_type == E.CONFIG
    assert {
        f.object
        for f in plan.facts.values()
        if f.subject == spec.subject and f.predicate == R.INCLUDES
    } == {"2000-0001", "3000-0001"}
