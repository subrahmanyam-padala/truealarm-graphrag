"""Deterministic query hints. Candidate search still runs in every selected channel."""

import re

from app.extraction.normalizer import CONTROL, PROTOCOL, control, protocol, skus
from app.graph.models import RelationshipType as R
from .keyword_search import canonical, tokens
from .models import QueryAnalysis, QueryIntent as I

SPEC_TERMS = {
    "humidity": r"humidity|relative humidity|\brh\b",
    "transmission": r"transmi|reporting interval|how often|frequency|frequently",
    "set point": r"set\s*point|190\s*°",
    "temperature": r"temperature|\btemp\b|°[fc]",
    "power": r"\bpower|powered|supply|supplied",
    "voltage": r"voltage|vdc|vac",
    "current": r"current|milliamp|μa|\b\d+\s*ma\b",
    "sensitivity": r"sensitivit",
    "spacing": r"spacing|distance between",
    "mounting": r"mount|box depth",
    "air velocity": r"velocity|air speed|airflow",
    "color": r"colou?r|white|black",
    "connections": r"connections?|terminals?|wire gauge|awg",
}
CATEGORY_TERMS = {
    "SensorBase": r"\bbases?\b",
    "SupervisedRelay": r"\bsupervised\b",
    "UnsupervisedRelay": r"\bunsupervised\b",
    "SmokeSensor": r"smoke|photoelectric",
    "HeatSensor": r"\bheat\b",
    "RemoteIndicator": r"indicator|remote led",
    "Accessory": r"adapter plate",
}


def relay_power_comparison(q: QueryAnalysis) -> bool:
    return (q.intent == I.COMPARISON and "power" in q.specifications
            and (R.RELAY in q.relationships or len(q.products) >= 4) and not {"current", "spacing"} & set(q.specifications)
            and "limited" not in q.concepts)


def analyze(question: str) -> QueryAnalysis:
    normalized = canonical(question)
    lower = normalized.casefold()
    products = skus(normalized)
    controls = list(dict.fromkeys(control(m[0]) for m in CONTROL.finditer(normalized)))
    stripped = normalized
    for model in products:
        stripped = stripped.replace(model, "")
    if re.search(r"control|panel|compatib|cdt|series", lower) or re.search(
        r"\b(?:4010|4008|4020|4100|4120)\b", stripped
    ):
        controls.extend(re.findall(r"\b[24]\d{3}\b(?!\s*CDT)", stripped, re.I))
    protocols = list(
        dict.fromkeys(protocol(m[0]) for m in PROTOCOL.finditer(normalized))
    )
    specs = [name for name, pattern in SPEC_TERMS.items() if re.search(pattern, lower)]
    categories = [
        name for name, pattern in CATEGORY_TERMS.items() if re.search(pattern, lower)
    ]
    if "relay" in lower and not any(c.endswith("Relay") for c in categories):
        categories.extend(["SupervisedRelay", "UnsupervisedRelay"])
    concepts = list(dict.fromkeys(tokens(normalized)))
    predicates = []
    if specs or re.search(r"specification|rating", lower):
        predicates.append(R.SPEC)
    if "relay" in lower:
        predicates.append(R.RELAY)
    if protocols or re.search(r"protocol|communicat", lower):
        predicates.append(R.PROTOCOL)
    if re.search(r"accessor|adapter|indicator", lower):
        predicates.append(R.ACCESSORY)
    if re.search(r"certif|listing|listed|standard|\bulc?\b|nema|approved", lower):
        predicates.append(R.CERT)
    if controls or re.search(
        r"compatib|support|panels?|control unit|bases?|work with|use with", lower
    ):
        predicates.extend([R.COMPATIBLE, R.INCOMPATIBLE])
    if "configuration" in lower:
        predicates.extend([R.CONFIG, R.INCLUDES])
    unsupported = bool(
        re.search(
            r"\b(price|pricing|costs?|warranty|purchase|buy|stock|inventory|shipping|weather|population|competitor|weight|lifespan|battery life)\b",
            lower,
        )
    )
    if unsupported or not concepts:
        intent = I.UNKNOWN
    elif re.search(r"compar|difference|\bvs\b|versus", lower):
        intent = I.COMPARISON
    elif ("relay" in lower or "configuration" in lower) and re.search(
        r"through|via|compatible bases|two.hop", lower
    ):
        intent = I.MULTI_HOP
    elif re.search(r"incompatib|not compatible|cannot|exclusion", lower) or (
        "2120 CDT" in controls and R.COMPATIBLE in predicates and products
    ):
        intent = I.INCOMPATIBILITY
    elif specs:
        intent = I.SPECIFICATION
    elif predicates:
        intent = I.COMPATIBILITY
    elif products:
        intent = I.PRODUCT_LOOKUP
    else:
        intent = I.GENERAL_INFORMATION
    return QueryAnalysis(
        normalized=normalized,
        intent=intent,
        products=products,
        controls=list(dict.fromkeys(controls)),
        protocols=protocols,
        specifications=specs,
        concepts=concepts,
        relationships=predicates,
        categories=categories,
        unsupported=unsupported,
    )
