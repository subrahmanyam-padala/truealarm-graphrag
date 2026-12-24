"""Resolve named endpoints separately from broad category seeds."""

from app.graph.models import EntityType as E
from .models import RetrievedEntity


def match_entities(analysis, entities):
    names = analysis.products + analysis.controls + analysis.protocols
    analysis.unknown_products = [p for p in analysis.products if p not in entities]
    matches = []
    for key, entity in sorted(entities.items()):
        if key in names:
            kind = (
                "exact" if key.casefold() in analysis.normalized.casefold() else "alias"
            )
        elif (
            entity.entity_type == E.PRODUCT
            and entity.category in analysis.categories
            and not entity.review_required
        ):
            kind = "category"
        else:
            continue
        matches.append(RetrievedEntity(**entity.model_dump(), match=kind))
    return sorted(matches, key=lambda item: item.match == "category")
