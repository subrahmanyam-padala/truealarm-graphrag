"""The only allowed technical and structural graph signatures."""

from .models import EntityType as E, RelationshipType as R

SUBJECTS = {E.PRODUCT, E.CONFIG, E.CONTROL}
OBJECTS = {E.PRODUCT, E.CONFIG, E.CONTROL, E.SPEC, E.CERT, E.PROTOCOL}

TECHNICAL = {
    R.COMPATIBLE: ({E.PRODUCT, E.CONFIG}, {E.PRODUCT, E.CONTROL}),
    R.INCOMPATIBLE: ({E.PRODUCT, E.CONFIG}, {E.CONTROL, E.PRODUCT}),
    R.RELAY: ({E.PRODUCT}, {E.PRODUCT}),
    R.PROTOCOL: (SUBJECTS, {E.PROTOCOL}),
    R.SPEC: ({E.PRODUCT, E.CONFIG}, {E.SPEC}),
    R.ACCESSORY: ({E.PRODUCT}, {E.PRODUCT}),
    R.CERT: ({E.PRODUCT, E.CONFIG}, {E.CERT}),
    R.CONFIG: ({E.PRODUCT}, {E.CONFIG}),
    R.INCLUDES: ({E.CONFIG}, {E.PRODUCT}),
}
SIGNATURES = {
    **TECHNICAL,
    R.SUBJECT: ({E.FACT}, SUBJECTS),
    R.OBJECT: ({E.FACT}, OBJECTS),
    R.SUPPORT: ({E.FACT}, {E.EVIDENCE}),
    R.SOURCE: ({E.FACT, E.EVIDENCE}, {E.DOCUMENT}),
    R.MENTION: (OBJECTS, {E.EVIDENCE}),
}


def check_signature(source: E, predicate: R, target: E) -> None:
    starts, ends = SIGNATURES[R(predicate)]
    if source not in starts or target not in ends:
        raise ValueError(f"Forbidden graph signature: {source} {predicate} {target}")
