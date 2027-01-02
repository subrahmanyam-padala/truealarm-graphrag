"""Deterministic traversal of the validated, document-local Neo4j snapshot."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import chain

from app.graph.models import RelationshipType as R, EntityType as E
from .keyword_search import tokens
from .models import GraphPath, RetrievedFact, QueryIntent as I
from .query_analyzer import relay_power_comparison


@dataclass
class Candidate:
    facts: tuple[RetrievedFact, ...]
    score: float
    reasons: list[str]

    @property
    def path(self):
        return GraphPath(
            nodes=[self.facts[0].subject] + [f.object for f in self.facts],
            fact_ids=[f.fact_id for f in self.facts],
            predicates=[f.predicate for f in self.facts],
            evidence_ids=[f.evidence_ids for f in self.facts],
        )


class GraphRetriever:
    def __init__(self, plan):
        self.entities = plan.entities
        self.conflicts = plan.conflicts
        self.by_evidence = defaultdict(list)
        self.outgoing = defaultdict(list)
        self.incoming = defaultdict(list)
        self.facts = {}
        self.terms = {}
        members = defaultdict(list)
        for f in plan.facts.values():
            if f.predicate == R.INCLUDES:
                members[f.subject].append(f.object)
        for key, f in sorted(plan.facts.items()):
            a, b = self.entities[f.subject], self.entities[f.object]
            if (
                a.review_required
                or b.review_required
                or f.validation_status != "verified"
            ):
                continue
            label = b.original_values[0]
            if b.specification:
                label = f"{b.specification.name} = {b.specification.original_value}"
            fact = RetrievedFact(
                **f.model_dump(),
                fact_id=key,
                subject_scope=a.original_values[0],
                object_label=label,
                members=sorted(members.get(f.subject, []) or members.get(f.object, [])),
                evidence_ids=[ref.evidence_id for ref in f.references],
            )
            self.facts[key] = fact
            self.terms[key] = set(tokens(fact.subject_scope + " " + label))
            self.outgoing[f.subject].append(fact)
            self.incoming[f.object].append(fact)
            for ref in fact.evidence_ids:
                self.by_evidence[ref].append(fact)

    def endpoints(self, fact_id):
        f = self.facts[fact_id]
        return self.entities[f.subject], self.entities[f.object]

    def search(self, q, matches, seeds, max_hops, max_paths):
        exact = {
            m.canonical_id
            for m in matches
            if m.match != "category" and not m.review_required
        }
        products = set(q.products)
        named = set(q.controls + q.protocols)
        words = set(q.concepts)
        categories = set(q.categories)
        seed_ids = {f.fact_id for ref in seeds for f in self.by_evidence.get(ref, ())}
        if products:
            starts = sorted(products & exact)
        else:
            starts = sorted(exact or {m.canonical_id for m in matches})
        edges = {}
        for node in starts:
            for f in chain(self.outgoing.get(node, ()), self.incoming.get(node, ())):
                edges[f.fact_id] = f
        if not products:
            for key, f in self.facts.items():
                if (
                    key in seed_ids
                    or words & self.terms[key]
                    or f.predicate in q.relationships
                ):
                    edges[key] = f
        paths = []
        for f in edges.values():
            paths.append((f,))
            if (
                max_hops == 2
                and f.subject in starts
                and f.predicate in (R.COMPATIBLE, R.CONFIG)
            ):
                for end in self.outgoing.get(f.object, ()):
                    if end.object == f.subject:
                        continue
                    if f.predicate == R.COMPATIBLE and end.predicate != R.RELAY:
                        continue
                    if f.predicate == R.CONFIG and end.predicate == R.INCLUDES:
                        continue
                    paths.append((f, end))
        candidates = []
        power = relay_power_comparison(q)
        scoped_spec = q.intent == I.MULTI_HOP and R.SPEC in q.relationships
        for steps in paths:
            last = steps[-1]
            left, right = self.endpoints(last.fact_id)
            # A request for both ranges needs each scope. A spacing rating
            # with an UL label cannot stand in for a temperature range.
            both_ranges = ("temperature" in q.specifications and
                           {"operating", "storage"} <= words and not products)
            if both_ranges:
                if last.predicate != R.SPEC:
                    continue
                terms = set(tokens(right.specification.name))
                if "temperature" not in terms or not terms & {"operating", "storage"}:
                    continue
                if "operating" in terms and "ul" in words and "ul" not in terms:
                    continue
            nodes = {steps[0].subject, last.subject, last.object, *last.members}
            if scoped_spec:
                if (len(steps) != 2 or steps[0].predicate != R.CONFIG
                        or last.predicate != R.SPEC
                        or not products.issubset(nodes)
                        or not set(tokens(right.specification.name)) & set(tokens(" ".join(q.specifications)))):
                    continue
            if power:
                if (last.predicate != R.SPEC or left.entity_type != E.CONFIG
                        or len(last.members) != 2
                        or right.specification.name not in (
                            "Separate power", "Power", "Externally supplied relay coil voltage"
                        )):
                    continue
                if products and not set(last.members) <= products:
                    continue
            if products and not products.intersection(nodes):
                continue
            if named and not named.intersection(nodes):
                continue
            if (
                len(products) > 1
                and q.intent != I.COMPARISON
                and not products.issubset(nodes)
            ):
                continue
            if last.predicate in (R.CONFIG, R.INCLUDES) and set(q.relationships) != {
                R.CONFIG,
                R.INCLUDES,
            }:
                continue
            if (
                q.products
                and q.intent == I.PRODUCT_LOOKUP
                and last.subject not in products
            ):
                continue
            if (
                last.predicate == R.RELAY
                and categories.intersection({"SupervisedRelay", "UnsupervisedRelay"})
                and right.category not in categories
            ):
                continue
            if left.entity_type == E.CONFIG and last.subject_scope in (
                "Supervised relay",
                "Unsupervised relay",
            ):
                category = last.subject_scope.replace(" relay", "Relay")
                if (
                    categories.intersection({"SupervisedRelay", "UnsupervisedRelay"})
                    and category not in categories
                ):
                    continue
            overlap = words.intersection(self.terms[last.fact_id])
            meaningful = (
                overlap
                - products
                - named
                - {
                    "sensor",
                    "relay",
                    "base",
                    "general",
                    "truealarm",
                    "range",
                    "rating",
                    "specification",
                    "operating",
                }
            )
            requested = last.predicate in q.relationships
            if not products and not named and not meaningful and not requested:
                continue
            score = 0
            reasons = []
            if products or named:
                score += 5
                reasons.append("named endpoint")
            if requested:
                score += 4
                reasons.append(last.predicate.value)
            if last.predicate == R.RELAY and R.RELAY in q.relationships:
                score += 8
            if (
                R.RELAY in q.relationships
                and q.intent == I.MULTI_HOP
                and not scoped_spec
                and last.predicate != R.RELAY
            ):
                continue
            if last.predicate == R.INCOMPATIBLE and (
                q.intent == I.INCOMPATIBILITY or q.controls
            ):
                score += 6
            if last.predicate == R.PROTOCOL and R.PROTOCOL in q.relationships:
                score += 4
            if (
                last.predicate == R.COMPATIBLE
                and right.entity_type == E.CONTROL
                and ("control" in words or "panel" in words)
            ):
                score += 5
            if last.predicate == R.SPEC:
                features = set(tokens(" ".join(q.specifications)))
                spec_terms = set(tokens(right.specification.name))
                targets = features & spec_terms
                setting = last.qualifiers.get("setting")
                if setting:
                    temperatures = {w for w in words if w.endswith(("°f", "°c"))}
                    if temperatures and not temperatures.intersection(tokens(setting)):
                        continue
                if not both_ranges and "temperature" in features and "temperature" in spec_terms:
                    for term in ("storage", "ul", "operating"):
                        if term in words and term not in spec_terms:
                            score -= 8
                if "current" in features and "current" in spec_terms:
                    for term in ("alarm", "supervisory"):
                        if term in words and term not in spec_terms:
                            score -= 8
                if "power" in features and "voltage" in spec_terms:
                    targets.add("power")
                if targets:
                    score += 6 + len(targets)
                    reasons.append("property " + ", ".join(sorted(targets)))
                elif features and not meaningful:
                    continue
                if (
                    "supervised" in words
                    and left.entity_type == E.CONFIG
                    and last.subject_scope == "Supervised relay"
                ):
                    score += 3
                if (
                    "power" in features
                    and "limited" in spec_terms
                    and "limited" not in words
                ):
                    score -= 5
            if meaningful:
                score += min(6, 2 * len(meaningful))
                reasons.append("terms " + ", ".join(sorted(meaningful)))
            if len(steps) == 2:
                if not products and steps[0].predicate == R.CONFIG:
                    continue
                if (
                    steps[0].predicate == R.COMPATIBLE
                    and R.RELAY not in q.relationships
                ):
                    continue
                score += 6 if q.intent == I.MULTI_HOP else -1
                reasons.append("two observed edges")
            if last.fact_id in seed_ids:
                score += 1
                reasons.append("source seed")
            if q.specifications and last.predicate != R.SPEC:
                score -= 6
            if q.intent == I.MULTI_HOP and len(steps) != 2:
                score -= 8
            if q.intent == I.PRODUCT_LOOKUP and last.predicate == R.SPEC:
                score += 3
            if score > 0:
                candidates.append(Candidate(steps, score, reasons))
        candidates.sort(key=lambda c: (-c.score, c.path.fact_ids))
        if not candidates:
            return []
        if power:
            # A configuration can be reached from either member. Keep one route
            # per fact, preferring the base as the starting point.
            selected = {}
            for candidate in candidates:
                fact = candidate.facts[-1]
                previous = selected.get(fact.fact_id)
                if previous is None or self.entities[candidate.facts[0].subject].category == "SensorBase":
                    selected[fact.fact_id] = candidate
            return list(selected.values())[:max_paths]
        # Keep close alternatives including opposing polarities for the same pair.
        focused = [c for c in candidates if c.facts[-1].predicate in q.relationships]
        if focused:
            candidates = focused
        best = candidates[0]
        if both_ranges:
            scopes = {}
            for candidate in candidates:
                spec = self.endpoints(candidate.facts[-1].fact_id)[1].specification
                scope = "storage" if "storage" in tokens(spec.name) else "operating"
                scopes.setdefault(scope, candidate)
            return list(scopes.values())[:max_paths]
        floor = max(1, best.score - 3)
        chosen = [
            c
            for c in candidates
            if c.score >= floor
            or (
                c.facts[-1].subject == best.facts[-1].subject
                and c.facts[-1].object == best.facts[-1].object
                and c.facts[-1].predicate in (R.COMPATIBLE, R.INCOMPATIBLE)
            )
        ]
        return chosen[:max_paths]
