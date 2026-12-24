"""Only rule-supported, correctly typed facts can enter the technical graph."""

from app.extraction.rule_extractor import Rules
from .models import GraphPlan, RelationshipType as R
from .schema import check_signature


def validate_plan(plan: GraphPlan) -> None:
    chunks = {c.evidence_id: c for c in plan.chunks}
    if (
        not chunks
        or len(chunks) != len(plan.chunks)
        or any(
            c.document_id != plan.document.document_id
            or c.source_file != plan.document.filename
            or c.page_number > plan.document.page_count
            for c in chunks.values()
        )
    ):
        raise ValueError("Invalid provenance for document")
    # Recreate the trusted set, independently of any model enrichment or caller edits.
    trusted = GraphPlan(
        document=plan.document, chunks=plan.chunks, warnings=plan.warnings
    )
    Rules(trusted).extract()
    if plan.entities != trusted.entities or plan.conflicts != trusted.conflicts:
        raise ValueError("Entity origins or conflict records changed")
    if not plan.facts or set(plan.facts) != set(trusted.facts):
        raise ValueError("Missing or unsupported assertions")
    for key, fact in plan.facts.items():
        source = plan.entities.get(fact.subject)
        target = plan.entities.get(fact.object)
        if not source or not target or source.review_required or target.review_required:
            raise ValueError("Unknown or disputed endpoint")
        check_signature(source.entity_type, fact.predicate, target.entity_type)
        if fact.predicate == R.RELAY and (
            source.category != "SensorBase"
            or target.category not in {"SupervisedRelay", "UnsupervisedRelay"}
        ):
            raise ValueError("Unverified relay category")
        baseline = trusted.facts[key]
        if fact.model_dump(exclude={"references"}) != baseline.model_dump(
            exclude={"references"}
        ):
            raise ValueError("Unsupported relationship or qualifier")
        if len(baseline.references) != len(fact.references):
            raise ValueError("Missing evidence")
        for actual, expected in zip(fact.references, baseline.references, strict=True):
            if actual.model_dump(exclude={"method"}) != expected.model_dump(
                exclude={"method"}
            ) or actual.method not in {expected.method, "gemini+rules"}:
                raise ValueError("Evidence reference mismatch")
