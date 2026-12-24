"""Canonical spelling without conflating product variants or converting units."""

import re
import unicodedata
from fractions import Fraction

from app.graph.models import ExtractedSpecification

DASHES = str.maketrans({c: "-" for c in "‐‑‒–—−﹣－"})
SKU = re.compile(r"(?<![\w-])\d{4}\s*-\s*\d{4}(?:-?[A-Z]+)?(?![\w-]|:\d)", re.I)
CONTROL = re.compile(r"\b(?:\d{4}ES|\d{4}U|\d{4}\s+(?:TrueAlarm\s+)?CDTs?)\b", re.I)
PROTOCOL = re.compile(r"\b(?:ID\s*NET|MAP\s*NET\s*(?:II|2))\b", re.I)
QUANTITY = re.compile(
    r"(?<![\w.])(-?(?:\d+ )?\d+/\d+|-?\d+(?:\.\d+)?)\s*"
    r"(°[CF]|%|μA|mA|A|VDC|VAC|mm²|AWG|ft/min|m/min|ft|in\.|m|seconds?)(?!\w)"
)


def clean(value: str) -> str:
    text = unicodedata.normalize("NFC", value).translate(DASHES).replace("µ", "μ")
    return " ".join(text.split())


def sku(value: str) -> str:
    text = clean(value).upper()
    if not SKU.fullmatch(text):
        raise ValueError("Invalid SKU")
    return re.sub(r"\s+", "", text)


def skus(text: str) -> list[str]:
    return list(dict.fromkeys(sku(m[0]) for m in SKU.finditer(clean(text))))


def protocol(value: str) -> str:
    name = clean(value)
    if not PROTOCOL.fullmatch(name):
        raise ValueError("Invalid protocol")
    return "IDNet" if name.upper().startswith("ID") else "MAPNET II"


def control(value: str) -> str:
    name = re.sub(r"\bTrueAlarm\s+", "", clean(value), flags=re.I).upper()
    return re.sub(r"\s*CDTS?$", " CDT", name)


def specification(name: str, value: str) -> ExtractedSpecification:
    normalized = re.sub(r"\bfour seconds\b", "4 seconds", clean(value), flags=re.I)
    normalized = re.sub(r"°\s+([FC])", r"°\1", normalized)
    matches = list(QUANTITY.finditer(normalized))
    return ExtractedSpecification(
        name=clean(name),
        original_value=value,
        normalized_value=normalized,
        numbers=[sum(float(Fraction(n)) for n in m[1].split()) for m in matches],
        units=[m[2] for m in matches],
    )
