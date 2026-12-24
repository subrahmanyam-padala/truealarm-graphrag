"""Rank channels independently, then fuse ranks and preserve complete paths."""

from collections import defaultdict
from app.extraction.normalizer import skus
from .models import RankingBreakdown, RetrievalMode as M


def rank(chunks, q, mode, vector, keyword, candidates, mentions, rrf_k, limit):
    graph = {}
    reasons = defaultdict(list)
    for candidate in candidates:
        for f in candidate.facts:
            for ref in f.evidence_ids:
                priority = candidate.score
                if (
                    f.predicate == "HAS_CONFIGURATION"
                    and ref not in candidate.facts[-1].evidence_ids
                ):
                    priority = max(1, priority - 8)
                graph[ref] = max(graph.get(ref, 0), priority)
                reasons[ref].extend(candidate.reasons)
    for ref in mentions:
        graph.setdefault(ref, 1)
        reasons[ref].append("entity mention")
    channels = {"vector": vector, "keyword": keyword, "graph": graph}
    ranks = defaultdict(dict)
    for name, channel in channels.items():
        for n, key in enumerate(sorted(channel, key=lambda k: (-channel[k], k)), 1):
            ranks[key][name] = n
    result = {}
    for key, positions in ranks.items():
        score = sum(
            (2 if name == "graph" else 1) / (rrf_k + r) for name, r in positions.items()
        )
        explanations = list(positions) + reasons[key]
        if mode == M.HYBRID and set(q.products).intersection(skus(chunks[key].text)):
            score += 0.75 / (rrf_k + 1)
            explanations.append("exact SKU")
        result[key] = RankingBreakdown(
            score=score,
            cosine=vector.get(key),
            bm25=keyword.get(key),
            graph=graph.get(key),
            ranks=positions,
            reasons=list(dict.fromkeys(explanations)),
        )
    ordered = sorted(result, key=lambda k: (-result[k].score, k))
    selected = set()
    if (
        not candidates
        and q.products
        and any(
            key in mentions and set(q.products) & set(skus(chunks[key].text))
            for key in ordered
        )
    ):
        selected.update([key for key in ordered if key in mentions][:limit])
    # Reserve the best citation per edge as an indivisible group before filling spare slots.
    kept = []
    for candidate in candidates:
        group = {
            min(f.evidence_ids, key=lambda k: (-result[k].score, k))
            for f in candidate.facts
        }
        if len(group | selected) <= limit:
            selected.update(group)
            kept.append(candidate)
    for key in ordered:
        if len(selected) >= limit:
            break
        selected.add(key)
    return {key: result[key] for key in ordered if key in selected}, kept, len(graph)
