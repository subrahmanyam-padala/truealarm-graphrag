"""Evaluate retrieval on the same reviewed questions in every mode."""

import json
from math import ceil
from pathlib import Path
from statistics import mean, median
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings
from app.graph.builder import atomic_write
from app.retrieval.models import RetrievalMode, RetrievalRequest
from app.retrieval.pipeline import RetrievalEngine
from evaluation.questions import expand


def measure(case, result, k, engine):
    gold = set(case["evidence_ids"])
    found = [e.evidence_id for e in result.evidence[:k]]
    hits = gold.intersection(found)
    if result.status == "retrieval_failed":
        raise RuntimeError("Retrieval failed")
    row = dict(
        number=case["number"],
        status=result.status,
        ms=result.diagnostics.retrieval_time_ms,
        retrieved=found,
        facts=[f.fact_id for f in result.facts],
        tags=case["tags"],
    )
    if not gold:
        row["unsupported"] = int(result.status == "insufficient_evidence")
        return row
    row.update(
        hit=int(bool(hits)),
        precision=len(hits) / k,
        recall=len(hits) / len(gold),
        mrr=1 / (1 + min(found.index(h) for h in hits)) if hits else 0,
    )
    if case["fact_ids"]:
        row["fact_recall"] = len(set(case["fact_ids"]) & set(row["facts"])) / len(
            case["fact_ids"]
        )
    if "ambiguous" in case["tags"]:
        row["ambiguity"] = int(result.status == "ambiguous" and bool(hits))
    context = json.loads(result.context or "{}")
    excerpts = context.get("source_excerpts", {})
    complete = all(
        any(
            ref in found
            and ref in excerpts
            and excerpts[ref]["text"] == engine.chunks[ref].text
            and excerpts[ref]["page_number"] == case["pages"][ref]
            for ref in group
        )
        for group in case["groups"]
    )
    if "multihop" in case["tags"]:
        row["multihop"] = int(complete)
        row["paths"] = int(
            all(
                case["fact_ids"][n : n + 2] in context.get("observed_paths", [])
                for n in range(0, len(case["fact_ids"]), 2)
            )
        )
    if "qualified" in case["tags"]:
        row["qualified"] = int(complete)
        verified = context.get("verified_facts", {})
        row["scoped_facts"] = int(
            all(
                key in verified
                and verified[key]["qualifiers"] == engine.graph.facts[key].qualifiers
                and verified[key]["members"] == engine.graph.facts[key].members
                for key in case["fact_ids"]
            )
        )
    return row


def summarize(rows):
    scores = {}
    for key in (
        "hit",
        "precision",
        "recall",
        "mrr",
        "multihop",
        "paths",
        "qualified",
        "scoped_facts",
        "unsupported",
        "ambiguity",
        "fact_recall",
    ):
        values = [row[key] for row in rows if key in row]
        if values:
            scores[key] = round(mean(values), 4)
    times = sorted(r["ms"] for r in rows)
    scores.update(
        n=len(rows),
        median_ms=round(median(times), 3),
        p95_ms=times[ceil(0.95 * len(times)) - 1],
    )
    return scores


def main():
    folder = Path(__file__).resolve().parent / "results" / "v2"
    settings = get_settings()
    started = perf_counter()
    engine = RetrievalEngine.open(settings, RetrievalMode.HYBRID)
    startup = round(perf_counter() - started, 3)
    cases = expand(engine)
    atomic_write(
        folder / "retrieval_questions.json",
        json.dumps(cases, indent=2, ensure_ascii=False),
    )
    k = settings.final_top_k
    results = {"k": k, "startup_seconds": startup, "modes": {}}
    for mode in RetrievalMode:
        engine.retrieve(RetrievalRequest(query="Sensor base options", mode=mode))
        rows = [
            measure(
                c,
                engine.retrieve(RetrievalRequest(query=c["query"], mode=mode)),
                k,
                engine,
            )
            for c in cases
        ]
        summary = summarize(rows)
        heldout = summarize([row for row in rows if "dev" not in row["tags"]])
        print(mode, summary, "heldout", heldout, flush=True)
        print(
            "Misses",
            [r["number"] for r in rows if r.get("hit") == 0],
            "incomplete context groups",
            [r["number"] for r in rows if r.get("qualified") == 0],
            flush=True,
        )
        results["modes"][mode] = {"overall": summary, "heldout": heldout, "cases": rows}
    atomic_write(folder / "retrieval_results.json", json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
