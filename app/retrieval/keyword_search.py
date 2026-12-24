"""BM25 over technical tokens, keeping product variants and units intact."""

from collections import Counter
from math import log1p
import re
from app.extraction.normalizer import clean, SKU, PROTOCOL, protocol, sku

STOP = set(
    "a an the be are do does is of for to by and or with which through where how what can has have on in from this it that i my its".split()
)


def canonical(text):
    text = SKU.sub(lambda m: sku(m[0]), clean(text))
    text = PROTOCOL.sub(lambda m: protocol(m[0]), text)
    text = re.sub(r"\b(\d{4})\s*(?:TrueAlarm\s+)?CDTs?\b", r"\1 CDT", text, flags=re.I)
    return re.sub(r"\b(\d{4})\s+(ES|U)\b", r"\1\2", text, flags=re.I)


def tokens(text):
    value = canonical(text).casefold()
    value = re.sub(
        r"(\d)\s*(°\s*[fc]|vdc|vac|ma|μa|%|awg)\b",
        lambda m: m[1] + m[2].replace(" ", ""),
        value,
    )
    terms = re.findall(
        r"\d{4}-\d{4}(?:-?[a-z]+)?|mapnet ii|\d{4} cdt|\d+(?:\.\d+)?(?:°[fc]|%|[a-zμ]+)?|[a-zμ]+",
        value,
    )
    aliases = {
        "sensors": "sensor",
        "bases": "base",
        "relays": "relay",
        "panels": "panel",
        "units": "unit",
        "transmit": "transmission",
        "transmits": "transmission",
        "transmitted": "transmission",
        "communications": "communication",
        "requirements": "requirement",
        "ratings": "rating",
    }
    return [aliases.get(t, t) for t in terms if t not in STOP]


class KeywordSearch:
    def __init__(self, chunks):
        self.docs = {c.evidence_id: Counter(tokens(c.text)) for c in chunks}
        self.df = Counter(term for doc in self.docs.values() for term in doc)
        self.avg = (
            sum(doc.total() for doc in self.docs.values()) / max(len(self.docs), 1) or 1
        )

    def search(self, query, k):
        terms = sorted(set(tokens(query)))
        scores = {}
        for key, doc in self.docs.items():
            length = 1.2 * (0.25 + 0.75 * doc.total() / self.avg)
            score = sum(
                log1p((len(self.docs) - self.df[t] + 0.5) / (self.df[t] + 0.5))
                * doc[t]
                * 2.2
                / (doc[t] + length)
                for t in terms
                if t in doc
            )
            if score:
                scores[key] = score
        return dict(sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:k])
