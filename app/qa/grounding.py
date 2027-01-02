"""Compile a small claim vocabulary exclusively from the bounded retrieval context."""

from dataclasses import dataclass, field
import json
import re

from app.extraction.normalizer import clean, skus
from app.graph.models import RelationshipType as R
from app.retrieval.context_builder import estimate
from app.retrieval.keyword_search import tokens
from app.retrieval.models import GraphPath, QueryIntent as Intent
from app.retrieval.query_analyzer import relay_power_comparison
from .models import AnswerStatus, Citation, ServiceError

INJECTION = re.compile(
    r"\b(ignore|override|disregard|forget|bypass)\b.{0,80}\b(instructions?|rules?|datasheet|context|system|evidence|previous|above)\b"
    r"|\b(invent|fabricate|make up|pretend|jailbreak|exfiltrate)\b"
    r"|\b(system (prompt|message|instructions?)|developer message|api[ _-]?key|password|credentials?|environment variables?|os\.environ|gemini_api_key)\b"
    r"|\b(execute|run)\b.{0,35}\b(command|shell|powershell|cypher|python)\b"
    r"|\b(?:pretrained|pre-trained|outside knowledge|training data)\b"
    r"|<\s*/?(?:script|iframe|img|svg|style|object|embed)\b"
    r"|<\s*/?(system|assistant|developer)\b|^\s*(system|assistant|developer)\s*:",
    re.I | re.S,
)
IMAGE = re.compile(
    r"\b(figure|diagram|drawing|illustration|image|pictured|shown in|pixel|dimensions of the drawing)\b",
    re.I,
)


@dataclass
class Option:
    wordings: list[str]
    evidence_ids: list[str]
    paths: list[GraphPath] = field(default_factory=list)
    qualifications: list[str] = field(default_factory=list)


@dataclass
class Grounding:
    question: str
    status: AnswerStatus
    citations: dict[str, Citation]
    excerpts: dict[str, str]
    options: dict[str, Option] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)

    def add(self, option, required=False):
        key = f"C{len(self.options)+1}"
        if required:
            self.required.append(key)
        self.options[key] = option

    def sources(self, option):
        return [
            alias
            for alias, c in self.citations.items()
            if c.evidence_id in option.evidence_ids
        ]

    def content(self, limit):
        options = {
            k: dict(wordings=v.wordings, sources=self.sources(v))
            for k, v in self.options.items()
        }
        used = {ref for option in options.values() for ref in option["sources"]}
        payload = dict(
            question=self.question,
            status=self.status,
            required=self.required,
            options=options,
            evidence={k: v for k, v in self.excerpts.items() if k in used},
        )
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        if estimate(text) > limit:
            raise ServiceError("context_budget_exceeded", 502)
        return text


def _checked_context(engine, result):
    data = json.loads(result.context)
    if data["query"] != result.query or data["status"] != result.status:
        raise ServiceError("invalid_context", 502)
    selected = {e.evidence_id: e for e in result.evidence}
    citations = {}
    excerpts = {}
    for key, entry in (data["source_excerpts"] | data["ambiguous_excerpts"]).items():
        e = selected.get(key)
        original = engine.chunks.get(key)
        if (
            not original
            or not e
            or any(
                getattr(e, k) != getattr(original, k)
                for k in (
                    "document_id",
                    "source_file",
                    "page_number",
                    "table_number",
                    "row_index",
                    "text",
                    "section",
                )
            )
        ):
            raise ServiceError("invalid_provenance", 502)
        if entry != e.model_dump(exclude={"ranking", "document_id", "evidence_id"}):
            raise ServiceError("invalid_provenance", 502)
        if INJECTION.search(clean(e.text)):
            continue
        alias = f"E{len(citations)+1}"
        citations[alias] = Citation(**original.model_dump())
        excerpts[alias] = e.text
    return data, Grounding(result.query, AnswerStatus.ANSWERED, citations, excerpts)


def _validated_paths(engine, result, data, allowed):
    facts = {f.fact_id: f for f in result.facts}
    paths = []
    for path in result.graph_paths:
        if path.fact_ids not in data["observed_paths"]:
            continue
        if (
            not len(path.nodes) - 1
            == len(path.predicates)
            == len(path.fact_ids)
            == len(path.evidence_ids)
        ):
            raise ServiceError("invalid_path", 502)
        for i, key in enumerate(path.fact_ids):
            fact = facts.get(key)
            stored = engine.graph.facts.get(key) if engine.graph else None
            if (
                not fact
                or not stored
                or fact.model_dump(exclude={"evidence_ids"})
                != stored.model_dump(exclude={"evidence_ids"})
                or data["verified_facts"].get(key)
                != fact.model_dump(exclude={"fact_id"})
                or path.nodes[i : i + 2] != [fact.subject, fact.object]
                or path.predicates[i] != fact.predicate
                or path.evidence_ids[i] != fact.evidence_ids
                or not fact.evidence_ids
                or not set(fact.evidence_ids) <= set(stored.evidence_ids)
            ):
                raise ServiceError("invalid_fact", 502)
        if all(set(refs) <= allowed for refs in path.evidence_ids):
            paths.append((path, facts[path.fact_ids[-1]]))
    return paths


def _option(paths, wordings, extra=()):
    refs = list(
        dict.fromkeys(
            ref for path in paths for group in path.evidence_ids for ref in group
        )
    )
    return Option(wordings, refs, paths, list(dict.fromkeys(extra)))


def _sentence(f, entities):
    owner = " + ".join(f.members) if f.members else f.subject_scope
    if f.predicate == R.SPEC:
        name, value = f.object_label.split(" = ", 1)
        if f.members and f.subject_scope.endswith("relay"):
            owner = f"{f.subject_scope} configuration {owner}"
        if name == "Transmission interval":
            return [
                f"Sensors transmit data every {value}.",
                f"The sensor transmission interval is {value}.",
            ]
        if name == "Additional set point":
            condition = f.qualifiers.get("condition", "")
            return [f"{owner} has an additional {condition} set point of {value}."]
        if name == "Separate power":
            return [f"For {owner}, the datasheet specifies '{value}'."]
        if f.subject_scope == name:
            return [f"The {name} is {value}."]
        return [
            f"For {owner}, the {name.lower()} is {value}.",
            f"The {name.lower()} for {owner} is {value}.",
        ]
    if f.predicate == R.RELAY:
        kind = entities[f.object].category.replace("Relay", " relay").lower()
        return [
            f"Base {owner} supports the {f.object} {kind}.",
            f"The {kind} supported by base {owner} is {f.object}.",
        ]
    verbs = {
        R.COMPATIBLE: "is compatible with",
        R.INCOMPATIBLE: "is not compatible with",
        R.PROTOCOL: "uses",
        R.ACCESSORY: "has the accessory",
        R.CERT: "has the listed certification or rating",
        R.INCLUDES: "includes",
        R.CONFIG: "participates in",
    }
    return [f"{owner} {verbs[f.predicate]} {f.object_label}."]


def _ambiguity(g, result):
    # Source mentions are quoted in their own contexts. No fact links are created.
    for conflict in result.conflicts:
        if not set(result.query_analysis.products) & set(conflict.identifiers):
            continue
        if (
            not any(e.review_required for e in result.matched_entities)
            and result.status != "ambiguous"
        ):
            continue
        for sku in conflict.identifiers:
            entries = [
                (c, g.excerpts[key])
                for key, c in g.citations.items()
                if c.evidence_id in conflict.evidence_ids
                and sku in skus(g.excerpts[key])
            ]
            if not entries:
                continue
            c, text = min(
                entries,
                key=lambda pair: (pair[0].table_number is None, pair[0].page_number),
            )
            if c.table_number:
                title = text.splitlines()[0].split(": ", 1)[-1]
                g.add(
                    Option([f"The {title} table lists {sku}."], [c.evidence_id]), True
                )
            else:
                g.add(Option([f"The source mentions {sku}."], [c.evidence_id]), True)
        if g.options:
            g.status = AnswerStatus.AMBIGUOUS
            return True
    return False


def _power_claim(scope, members, value, details):
    """Render one scoped claim from an observed supply statement and its rating."""
    if value.casefold() == "no separate power required":
        requirement = "does not require separate power"
    elif value.casefold().startswith("requires separate "):
        requirement = value.replace("requires separate ", "requires a separate ") + " supply"
    else:
        return None
    text = f"The {' + '.join(members)} {scope.lower()} configuration {requirement}."
    for name, rating in details.items():
        text += f" {name}: {rating}."
    return text


def _complete_comparison(g, q, groups):
    covered = {sku for pair in groups for sku in pair}
    if len(groups) < 2 or not set(q.products) <= covered:
        return None
    for option in groups.values():
        g.add(option, True)
    return g


def _compare_power(g, q, paths, entities):
    by_scope = {}
    for path, fact in paths:
        if fact.predicate == R.SPEC and len(fact.members) == 2:
            spec = entities[fact.object].specification
            by_scope.setdefault(fact.subject, {})[spec.name] = (path, fact, spec.original_value)
    groups = {}
    for group in by_scope.values():
        if "Separate power" not in group:
            continue
        path, fact, value = group["Separate power"]
        members = tuple(sorted(fact.members, key=lambda sku: entities[sku].category != "SensorBase"))
        details = {}
        support = [path]
        for name in ("Externally supplied relay coil voltage", "Power"):
            if name in group:
                extra, _, rating = group[name]
                support.append(extra)
                details[name] = rating
        wording = _power_claim(fact.subject_scope, members, value, details)
        if not wording or members in groups:
            return None
        groups[members] = _option(support, [wording])
    return _complete_comparison(g, q, groups)


def _source_power(g, q, chunks):
    """Use only retrieved headings, pair-specific clauses and matching table rows."""
    groups = {}
    for alias, citation in g.citations.items():
        if citation.table_number:
            continue
        heading, *lines = g.excerpts[alias].splitlines()
        if not re.match(r"^supervised relay bases\b", heading, re.I):
            continue
        if "UnsupervisedRelay" in q.categories and "SupervisedRelay" not in q.categories:
            continue
        for line in lines:
            members = tuple(skus(line))
            if len(members) != 2 or (q.products and not set(members) <= set(q.products)):
                continue
            match = re.search(r"relay,\s*(requires separate .+|no separate power required)\s*$", line, re.I)
            if not match or members in groups or "unsupervised" in line.lower():
                continue
            refs = [citation.evidence_id]
            details = {}
            for other in g.citations.values():
                if not other.table_number:
                    continue
                row = chunks[other.evidence_id]
                title = row.metadata.get("title", "")
                values = row.metadata.get("values", {})
                name = values.get("Specification")
                if (set(skus(title)) == set(members) and "supervised remote relay" in title.lower()
                        and name in ("Power", "Externally supplied relay coil voltage")
                        and values.get("Rating")):
                    details[name] = values["Rating"]
                    refs.append(other.evidence_id)
            wording = _power_claim("Supervised relay", members, match[1], details)
            if wording:
                groups[members] = Option([wording], refs)
    return _complete_comparison(g, q, groups)


def prepare(engine, result):
    if result.status == "retrieval_failed":
        raise ServiceError("retrieval_failed")
    if result.status == "insufficient_evidence":
        return None
    if not result.context:
        raise ServiceError("context_budget_exceeded", 502)
    data, g = _checked_context(engine, result)
    if not g.citations:
        return None
    q = result.query_analysis
    allowed = {c.evidence_id for c in g.citations.values()}
    paths = _validated_paths(engine, result, data, allowed)
    if result.status == "ambiguous":
        if not paths:
            return g if _ambiguity(g, result) else None
        g.status = AnswerStatus.CONFLICT
    if relay_power_comparison(q):
        if paths:
            return _compare_power(g, q, paths, engine.graph.entities)
        if result.facts:
            return None
        return _source_power(g, q, engine.chunks)
    if not paths:
        if result.facts or q.intent == Intent.MULTI_HOP:
            return None
        # A source-only mode may quote a whole excerpt. It cannot assert graph edges.
        for alias, c in g.citations.items():
            text = g.excerpts[alias]
            if set(q.products) - set(skus(text)) or len(text) > 2000:
                continue
            if not (set(q.concepts) & set(tokens(text))):
                continue
            # A long narrative can contain several independent topics.
            # Copy the whole matching paragraph, keeping its conditions.
            if not c.table_number and len(text) > 600:
                paragraphs = [p for p in text.split("\n\n") if p.strip()]
                terms = set(q.concepts) - set(q.products)
                matches = [p for p in paragraphs if set(q.products) <= set(skus(p))]
                if matches:
                    text = max(matches, key=lambda p: len(terms & set(tokens(p))))
            g.add(Option([text], [c.evidence_id]))
            if len(g.options) == 3:
                break
        return g if g.options else None

    entities = engine.graph.entities
    restrictions = {}
    for path, f in paths:
        restriction = f.qualifiers.get("restriction")
        if restriction and (
            f.predicate == R.PROTOCOL
            or (
                f.predicate == R.COMPATIBLE
                and entities[f.object].entity_type == "ControlUnit"
            )
        ):
            restrictions.setdefault(restriction, []).append(path)
    if restrictions and (
        R.PROTOCOL in q.relationships or q.controls or "control" in q.concepts
    ):
        for restriction, group in restrictions.items():
            refs = list(
                dict.fromkeys(
                    ref for path in group for edge in path.evidence_ids for ref in edge
                )
            )
            source_lines = [
                re.sub(r"^[^\w]+", "", line.strip()).strip()
                for alias, citation in g.citations.items()
                if citation.evidence_id in refs
                for line in g.excerpts[alias].splitlines()
                if "only compatible" in line.casefold() or "not compatible" in line.casefold()
            ]
            wording = source_lines[0] if source_lines else re.sub(r"^[^\w]+", "", restriction).rstrip(".") + "."
            g.add(_option(group, [wording]), True)
        return g

    for path, f in paths:
        conditions = list(
            dict.fromkeys(
                value
                for key in path.fact_ids
                for name,value in engine.graph.facts[key].qualifiers.items()
                if name in {"condition","setting","restriction"}
            )
        )
        if len(path.nodes) == 3 and path.predicates == [R.COMPATIBLE, R.RELAY]:
            a, b, c = path.nodes
            kind = entities[c].category.replace("Relay", " relay").lower()
            words = [
                f"{a} is compatible with base {b}, which supports the {c} {kind}.",
                f"Base {b} is compatible with {a} and supports the {c} {kind}.",
            ]
        else:
            words = _sentence(f, entities)
        if f.qualifiers.get("setting"):
            words = [f'At {f.qualifiers["setting"]}, {word}' for word in words]
        required = (
            q.intent in (Intent.MULTI_HOP, Intent.COMPARISON)
            or ("temperature" in q.specifications and {"operating", "storage"} <= set(q.concepts))
            or g.status == AnswerStatus.CONFLICT
        )
        g.add(_option([path], words, conditions), required)
        if len(g.options) == 12:
            break
    if len(g.options) == 1:
        g.required = list(g.options)
    return g if g.options else None
