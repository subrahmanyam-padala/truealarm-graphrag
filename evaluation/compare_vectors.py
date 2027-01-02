"""Paired retrieval-only benchmark. Run with python -m evaluation.compare_vectors."""
from collections import defaultdict
from statistics import mean
from time import perf_counter

from app.config import ROOT, get_settings
from app.graph.builder import select_document
from app.graph.connection import Neo4jConnection
from app.ingestion.models import IngestionManifest
from app.retrieval.models import RetrievalRequest
from app.retrieval.pipeline import RetrievalEngine
from app.retrieval.query_analyzer import analyze
from app.retrieval.vector_index import VectorIndex
from evaluation.qa_metrics import retrieval_summary
from evaluation.qa_runner import MODES, OUT, load, save
from evaluation.qa_scorer import retrieval


def main():
    settings = get_settings()
    settings.require_v2()
    if settings.vector_backend != "neo4j":
        raise ValueError("Set VECTOR_BACKEND=neo4j for comparison")
    data, chunks, _, gold = load(settings)
    directory = select_document(settings, None)
    manifest = IngestionManifest.model_validate_json((directory / "manifest.json").read_bytes())
    start = perf_counter()
    engine = RetrievalEngine.open(settings, "hybrid")
    native = engine.index
    connection = Neo4jConnection(settings)
    native.connection = connection
    try:
        exact = VectorIndex(ROOT / "data/indexes", manifest, list(chunks.values()), native.encoder)
        exact.load()
        saved = native.inspect()
        if any(not (saved[r.evidence_id] == v).all()
               for r, v in zip(exact.records, exact.vectors, strict=True)):
            raise ValueError("Vector mismatch")
        startup = round((perf_counter() - start) * 1000, 3)
        cases = data["cases"]
        k = settings.final_top_k
        records = defaultdict(list)
        scores = defaultdict(list)
        overlaps = defaultdict(list)
        diffs = []
        for n, case in enumerate(cases):
            query = case["question"]
            start = perf_counter()
            vector = native.encoder.encode([analyze(query).normalized])[0]
            encoding_ms = (perf_counter() - start) * 1000
            for mode in MODES:
                pair = {}
                backends = [("numpy", exact), ("neo4j", native)]
                if n % 2:
                    backends.reverse()
                for label, index in backends:
                    engine.index = index
                    engine.settings = settings.model_copy(update={"vector_backend": label})
                    result = engine.retrieve(RetrievalRequest(query=query, mode=mode),
                                             query_vector=vector)
                    row = dict(question_id=case["question_id"], response=result.model_dump(mode="json"))
                    if result.status == "retrieval_failed":
                        row["error"] = "retrieval_failed"
                    elif mode in ("vector", "hybrid"):
                        row["response"]["diagnostics"]["retrieval_time_ms"] += encoding_ms
                    for split in ("all", case["split"]):
                        key = f"{label}/{mode}/{split}"
                        records[key].append(row)
                        scores[key].append(retrieval(case, row, k))
                    pair[label] = [e.evidence_id for e in result.evidence]
                a, b = pair["numpy"], pair["neo4j"]
                union = set(a) | set(b)
                for split in ("all", case["split"]):
                    overlaps[f"{mode}/{split}"].append(len(set(a) & set(b))/len(union) if union else 1)
                if a != b:
                    diffs.append(dict(case=case["question_id"], mode=mode,
                                      same_set=set(a)==set(b), results=pair))
        metrics = {}
        for key, rows in records.items():
            summary = retrieval_summary(scores[key], rows, k)
            summary["failures"] = sum("error" in r for r in rows)
            summary["failure_rate"] = summary["failures"] / len(rows)
            summary["first_ms"] = rows[0]["response"]["diagnostics"]["retrieval_time_ms"]
            summary["overlap"] = round(mean(overlaps[key.split("/", 1)[1]]), 6)
            metrics[key] = summary
            print(key, *(summary.get(x, {}).get("mean") for x in ("hit","precision","recall","mrr","paths")),
                  summary.get("median_ms"), summary.get("p95_ms"), summary["overlap"], summary["failures"])
        save(OUT / "comparison.json", dict(gold=gold, startup_ms=startup, metrics=metrics, differences=diffs))
        print("Startup ms", startup, "changed rankings", len(diffs))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
