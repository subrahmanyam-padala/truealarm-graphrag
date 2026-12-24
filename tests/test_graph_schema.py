import pytest
from pydantic import ValidationError

from app.graph.models import (
    EntityType as E,
    RelationshipType as R,
    ExtractedRelationship,
)
from app.graph.schema import check_signature
from app.graph.validation import validate_plan
from tests.graph_fixtures import example


def test_allowlist_and_directions() -> None:
    check_signature(E.CONFIG, R.SPEC, E.SPEC)
    with pytest.raises(ValueError):
        check_signature(E.SPEC, R.SPEC, E.CONFIG)
    with pytest.raises(ValidationError):
        ExtractedRelationship(subject="a", object="b", predicate="UNKNOWN] DELETE n")


def test_reject_injected_claim_or_bad_citation() -> None:
    plan = example()
    fact = next(iter(plan.facts.values()))
    fact.qualifiers["scope"] = "every sensor"
    with pytest.raises(ValueError, match="Unsupported"):
        validate_plan(plan)
    plan = example()
    fact = next(iter(plan.facts.values()))
    fact.references[0].excerpt = "made up"
    with pytest.raises(ValueError, match="Evidence reference"):
        validate_plan(plan)
