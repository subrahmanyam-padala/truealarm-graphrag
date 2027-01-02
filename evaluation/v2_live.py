"""Run the bounded V2 QA sample once, with a private resumable checkpoint."""
import argparse
import json
import time

import httpx

from app.config import get_settings
from app.schemas import Health
from evaluation.qa_runner import MODEL, OUT, load, request, save

SAMPLE = [
    ("hybrid", "QA-007"), ("hybrid", "QA-015"), ("hybrid", "QA-024"),
    ("hybrid", "QA-029"), ("hybrid", "QA-017"), ("hybrid", "QA-028"),
    ("keyword", "QA-029"), ("hybrid", "QA-038"), ("hybrid", "QA-034"),
    ("hybrid", "QA-036"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="m11-after", choices=["m11-after", "review"])
    args = parser.parse_args()
    settings = get_settings()
    settings.require_v2()
    data, _, _, gold = load(settings)
    cases = {c["question_id"]: c for c in data["cases"]}
    folder = OUT / args.run
    retrieval = json.loads((folder / "retrieve.json").read_bytes())
    if retrieval["config"]["gold"] != gold or retrieval["config"]["backend"] != "neo4j":
        raise ValueError("Run the matching Neo4j retrieval benchmark first")
    path = folder / "live.json"
    config = dict(gold=gold, model=MODEL, backend="neo4j", kind="live")
    planned = [mode + "/" + key for mode, key in SAMPLE]
    state = json.loads(path.read_bytes()) if path.exists() else dict(
        config=config, planned=planned, records={}, requests=0)
    if state["config"] != config or state["planned"] != planned:
        raise ValueError("Different checkpoint")
    with httpx.Client(base_url=settings.backend_url, trust_env=False, timeout=150) as http:
        health = Health.model_validate(http.get("/health").json())
        if not (health.qa_ready and health.retrieval_ready and health.gemini_model == MODEL
                and health.vector_backend == "neo4j"):
            raise RuntimeError("V2 QA is unavailable")
        for mode, key in SAMPLE:
            name = mode + "/" + key
            if name in state["records"]:
                continue
            if name not in retrieval["records"] or retrieval["records"][name].get("error"):
                raise ValueError("Missing retrieval record")
            if state["requests"]:
                time.sleep(5)
            row = request(http, "live", cases[key], mode, settings.final_top_k)
            state["records"][name] = row
            state["requests"] += 1
            save(path, state)
            print(name, row.get("error") or row["response"]["status"], row["wall_ms"], flush=True)
            if row.get("error") and row["error"] != "claim_validation_failed":
                print("Stopped after service failure")
                break


if __name__ == "__main__":
    main()
