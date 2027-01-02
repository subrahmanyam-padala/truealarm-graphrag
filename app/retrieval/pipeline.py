"""Reusable retrieval engine. Startup validates local data once per engine."""

from time import perf_counter

from app.extraction.normalizer import skus
from app.extraction.pipeline import load_plan
from app.graph.builder import select_document
from app.graph.models import ExtractionConflict, RelationshipType as R
from app.graph.reader import load_graph
from app.ingestion.models import IngestionManifest

from .context_builder import build_context, estimate
from .embeddings import Encoder
from .entity_matcher import match_entities
from .graph_retriever import GraphRetriever
from .keyword_search import KeywordSearch, tokens
from .models import (
    RetrievalMode as M,
    RetrievalRequest,
    RetrievalResult,
    RetrievalDiagnostics,
    RetrievedEvidence,
    QueryIntent as I,
)
from .query_analyzer import analyze, relay_power_comparison
from .ranker import rank
from .vector_index import VectorIndex
from .neo4j_vector import Neo4jVectorIndex


class RetrievalEngine:
    def __init__(self, settings, source, index=None, graph=None):
        self.settings = settings
        self.chunks = {c.evidence_id: c for c in source.chunks}
        self.keyword = KeywordSearch(source.chunks)
        self.graph = graph
        self.index = index
        self.products = {key: set(skus(c.text)) for key, c in self.chunks.items()}
        self.known = set().union(*self.products.values())
        self.review = {
            model
            for w in source.warnings
            if w.code == "unconfirmed_example"
            for model in skus(w.message)
        }

    @classmethod
    def open(cls, settings, mode=None, document=None):
        mode = mode or settings.retrieval_mode
        directory = select_document(settings, document)
        marker = (directory / "manifest.json").read_bytes()
        source = load_plan(directory)
        if (directory / "manifest.json").read_bytes() != marker:
            raise ValueError("Source changed")
        index = graph = None
        if mode in (M.VECTOR, M.HYBRID):
            if settings.vector_backend == "neo4j":
                index = Neo4jVectorIndex(settings, source, Encoder(settings))
                index.inspect()
            else:
                index = VectorIndex(
                    settings.data_dir / "indexes",
                    IngestionManifest.model_validate_json(marker),
                    source.chunks,
                    Encoder(settings),
                )
                index.load()
        if mode in (M.GRAPH, M.HYBRID):
            graph = GraphRetriever(load_graph(settings, source))
        return cls(settings, source, index, graph)

    def retrieve(self, request: RetrievalRequest, *, query_vector=None) -> RetrievalResult:
        start = perf_counter()
        s = self.settings
        mode = M(request.mode or s.retrieval_mode)
        q = analyze(request.query)
        diagnostics = RetrievalDiagnostics(vector_backend=s.vector_backend)
        result = RetrievalResult(
            query=request.query,
            mode=mode,
            query_analysis=q,
            status="insufficient_evidence",
            diagnostics=diagnostics,
        )
        use_graph = mode in (M.GRAPH, M.HYBRID)
        try:
            vector = keyword = {}
            candidates = []
            mentions = set()
            if mode in (M.VECTOR, M.HYBRID):
                if self.index is None:
                    raise RuntimeError("Missing index")
                if query_vector is None:
                    vector = self.index.search(q.normalized, s.vector_top_k)
                else:
                    vector = self.index.search_vector(query_vector, s.vector_top_k)
                diagnostics.vector_candidates = len(vector)
            if mode in (M.KEYWORD, M.HYBRID):
                query = q.normalized
                if mode == M.KEYWORD and relay_power_comparison(q):
                    # A supply requirement can be indexed as coil voltage.
                    query += " coil voltage"
                keyword = self.keyword.search(query, s.keyword_top_k)
                diagnostics.keyword_candidates = len(keyword)
            q.unknown_products = sorted(set(q.products) - self.known)
            if use_graph:
                if self.graph is None:
                    raise RuntimeError("Missing graph")
                result.matched_entities = match_entities(q, self.graph.entities)
                candidates = self.graph.search(
                    q,
                    result.matched_entities,
                    set(vector) | set(keyword),
                    s.graph_max_hops,
                    s.graph_max_paths,
                )
                for item in result.matched_entities:
                    if item.match != "category" and (
                        item.review_required or q.intent == I.PRODUCT_LOOKUP
                    ):
                        mentions.update(
                            self.graph.entities[item.canonical_id].evidence_ids
                        )
                result.conflicts = [
                    c
                    for c in self.graph.conflicts
                    if set(q.products) & set(c.identifiers)
                ]
                for conflict in (
                    result.conflicts if set(q.products) & self.review else ()
                ):
                    for product in conflict.identifiers:
                        refs = [
                            key
                            for key in conflict.evidence_ids
                            if product in self.products[key]
                        ]
                        if refs:
                            mentions.add(
                                min(
                                    refs,
                                    key=lambda k: (
                                        (
                                            self.chunks[k].metadata.get("values") or {}
                                        ).get("SKU")
                                        != product,
                                        k,
                                    ),
                                )
                            )
            # An unresolved identifier is a source lookup. Avoid promoting
            # unrelated verified edges for the other SKU into a conflict.
            if set(q.products) & self.review:
                candidates = []
            ranked, paths, diagnostics.graph_candidates = rank(
                self.chunks,
                q,
                mode,
                vector,
                keyword,
                candidates,
                mentions,
                s.rrf_k,
                request.top_k or s.final_top_k,
            )
            self._assemble(result, ranked, paths, use_graph)
        except (RuntimeError, ValueError, OSError, KeyError):
            result.status = "retrieval_failed"
            result.facts = []
            result.graph_paths = []
            result.evidence = []
            diagnostics.warnings.append(
                "Requested retrieval component unavailable or inconsistent."
            )
        result.context = build_context(result, s.max_context_tokens)
        diagnostics.context_tokens_estimate = estimate(result.context)
        if not result.context:
            diagnostics.warnings.append("Context budget cannot fit complete content.")
        diagnostics.retrieval_time_ms = round((perf_counter() - start) * 1000, 3)
        return result

    def _assemble(self, result, ranked, paths, use_graph):
        q = result.query_analysis
        dispute = set(q.products) & self.review
        if dispute and not result.conflicts:
            refs = [k for k, v in self.products.items() if v & dispute]
            if refs:
                result.conflicts = [
                    ExtractionConflict(
                        reason="Unconfirmed example",
                        identifiers=sorted(dispute),
                        evidence_ids=refs,
                    )
                ]
        if q.unsupported or q.unknown_products or not ranked:
            result.diagnostics.warnings.append(
                "Unknown identifier, unsupported topic or no candidates."
            )
            return
        words = (
            set(q.concepts)
            - set(q.products)
            - {
                "sensor",
                "truealarm",
                "model",
                "product",
                "tell",
                "about",
                "give",
                "show",
                "please",
                "information",
                "known",
                "listed",
                "look",
                "up",
                "describe",
                "details",
                "sku",
            }
        )
        overlap = any(words.intersection(tokens(self.chunks[k].text)) for k in ranked)
        exact = all(any(p in self.products[k] for k in ranked) for p in q.products)
        if not dispute and (
            not exact or (not overlap and not paths and (words or not q.products))
        ):
            return
        if (
            use_graph
            and (q.products or q.controls)
            and q.intent in (I.COMPATIBILITY, I.INCOMPATIBILITY, I.MULTI_HOP)
            and not dispute
        ):
            relay_request = (
                R.RELAY in q.relationships
                and not (q.intent == I.MULTI_HOP and R.SPEC in q.relationships)
                and not q.controls
                and R.ACCESSORY not in q.relationships
            )
            if (
                not paths
                or (
                    q.intent == I.MULTI_HOP
                    and not any(len(p.facts) == 2 for p in paths)
                )
                or (
                    relay_request
                    and not any(p.facts[-1].predicate == R.RELAY for p in paths)
                )
            ):
                result.diagnostics.warnings.append(
                    "No complete verified relationship for these endpoints."
                )
                return
        if q.intent == I.PRODUCT_LOOKUP and words and not overlap and not dispute:
            return
        facts = {}
        for candidate in paths:
            path = candidate.path
            path.evidence_ids = [
                [k for k in ids if k in ranked] for ids in path.evidence_ids
            ]
            for fact, refs in zip(candidate.facts, path.evidence_ids, strict=True):
                facts[fact.fact_id] = fact.model_copy(update={"evidence_ids": refs})
            result.graph_paths.append(path)
        result.facts = list(facts.values())
        for f in result.facts:
            if f.predicate == R.INCOMPATIBLE:
                for other in result.facts:
                    if other.predicate == R.COMPATIBLE and (f.subject, f.object) == (
                        other.subject,
                        other.object,
                    ):
                        result.conflicts.append(
                            ExtractionConflict(
                                reason="Opposing relationships. Check qualifications independently.",
                                identifiers=[f.subject, f.object],
                                evidence_ids=sorted(
                                    set(f.evidence_ids + other.evidence_ids)
                                ),
                            )
                        )
                        dispute.add(f.subject)
        support = {key for f in result.facts for key in f.evidence_ids}
        for key, ranking in ranked.items():
            status = "verified_support" if key in support else "source"
            if self.review & self.products[key]:
                status = "ambiguous"
            result.evidence.append(
                RetrievedEvidence(
                    **self.chunks[key].model_dump(), status=status, ranking=ranking
                )
            )
        result.status = "ambiguous" if dispute else "evidence_found"
