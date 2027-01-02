"""Evaluate a pinned question set through the existing HTTP API.

Private checkpoints contain source text. The historical retrieval benchmark
is independent and is never overwritten.
"""

import argparse
from collections import Counter
import hashlib
import json
import re
import time
from pathlib import Path

import httpx
from pydantic import ValidationError

from app.config import get_settings
from app.extraction.pipeline import load_plan
from app.graph.builder import atomic_write
from app.graph.models import GraphPlan
from app.graph.validation import validate_plan
from app.qa.models import AnswerResponse
from app.retrieval.models import RetrievalMode, RetrievalResult
from app.schemas import Health

ROOT = Path(__file__).resolve().parent
GOLD = ROOT / "qa_questions.json"
OUT = ROOT / "results" / "v2"
MODES = [m.value for m in RetrievalMode]
MODEL = "gemini-3.5-flash-lite"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_dataset(data, plan):
    doc = plan.document
    if data["sha256"] != doc.sha256 or data["revision"] != doc.revision:
        raise ValueError("Wrong document revision")
    chunks = {c.evidence_id: c for c in plan.chunks}
    ids, questions = set(), set()
    for case in data["cases"]:
        key, question = case["question_id"], case["question"]
        if key in ids or question in questions or not question.strip():
            raise ValueError("Duplicate or empty question")
        ids.add(key)
        questions.add(question)
        if case["split"] == "heldout" and case["prior_exposure"]:
            raise ValueError("Exposed held-out question")
        refs = set(case["expected_evidence_ids"])
        if refs != {r for group in case["evidence_groups"] for r in group} or not refs <= chunks.keys():
            raise ValueError(f"Invalid evidence for {key}")
        if {chunks[r].page_number for r in refs} != set(case["expected_pages"]):
            raise ValueError(f"Invalid pages for {key}")
        if bool(refs) != bool(case["expected_claims"]) or bool(refs) != (
                case["expected_status"] in ("answered", "ambiguous")):
            raise ValueError(f"Inconsistent expectations for {key}")
        if any(not group for group in case["evidence_groups"] + case["expected_claims"]):
            raise ValueError(f"Empty group for {key}")
        for forbidden in case["forbidden_claims"]:
            re.compile(forbidden)
        for fid in case["expected_facts"]:
            fact = plan.facts.get(fid)
            if not fact or not any(ref.evidence_id in refs for ref in fact.references):
                raise ValueError(f"Fact missing reviewed support for {key}")
        for path in case["required_paths"]:
            if not (len(path["nodes"]) == 3 and len(path["predicates"]) == len(path["fact_ids"]) == 2):
                raise ValueError("Invalid path length")
            for j, fid in enumerate(path["fact_ids"]):
                fact = plan.facts[fid]
                if (fid not in case["expected_facts"] or path["nodes"][j:j+2] != [fact.subject, fact.object]
                        or path["predicates"][j] != fact.predicate):
                    raise ValueError(f"Invalid directed path for {key}")
        if case["category"] == "multihop" and not case["required_paths"]:
            raise ValueError("Missing multihop target")
    if not ids:
        raise ValueError("Empty dataset")
    return chunks


def load(settings, dataset=GOLD):
    raw = dataset.read_bytes()
    data = json.loads(raw)
    doc = "doc_" + digest(settings.pdf_path.read_bytes())
    source = load_plan(settings.data_dir / "processed" / doc)
    plan = GraphPlan.model_validate_json((settings.data_dir / "graph" / doc / "plan.json").read_bytes())
    validate_plan(plan)
    if source.chunks != plan.chunks or source.document != plan.document:
        raise ValueError("Graph and source disagree")
    chunks = validate_dataset(data, plan)
    return data, chunks, plan, digest(raw)


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2))


def checkpoint(path, config):
    if path.exists():
        saved = json.loads(path.read_bytes())
        if saved["config"] != config:
            raise ValueError("Configuration changed. Choose a separate run name.")
        return saved
    return {"config": config, "records": {}, "requests": 0, "sessions": [], "planned": []}


def request(http, kind, case, mode, k):
    question = case["question"]
    body = {"mode": mode, "question": question} if kind == "live" else {
        "mode": mode, "query": question, "top_k": k}
    row = {"mode": mode, "question_id": case["question_id"]}
    start = time.perf_counter()
    try:
        response = http.post("/ask" if kind == "live" else "/retrieve", json=body)
        row["http"] = response.status_code
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError
        if response.status_code != 200 and "detail" in data:
            row["error"] = data["detail"] if data["detail"] in (
                "graph_unavailable_or_stale","index_unavailable_or_stale","source_unavailable_or_stale",
                "gemini_rate_limited","gemini_timeout","capacity_exceeded","gemini_unavailable"
            ) else "http_error"
        else:
            if kind == "live":
                obj = AnswerResponse.model_validate(data)
                if obj.question != question or obj.retrieval_mode != mode:
                    raise ValueError
                if obj.diagnostics and obj.diagnostics.model not in (None, MODEL):
                    raise ValueError("Wrong model")
                if obj.status == "generation_failed":
                    row["error"] = obj.error_code or "generation_failed"
            else:
                obj = RetrievalResult.model_validate(data)
                if obj.query != question or obj.mode != mode or response.status_code != 200:
                    raise ValueError
                if obj.status == "retrieval_failed":
                    row["error"] = "retrieval_failed"
            row["response"] = obj.model_dump(mode="json")
    except httpx.TimeoutException:
        row["error"] = "request_timeout"
    except httpx.HTTPError:
        row["error"] = "backend_unavailable"
    except (ValueError, TypeError, ValidationError):
        row["error"] = "invalid_response"
    row["wall_ms"] = round((time.perf_counter()-start)*1000, 3)
    return row


def run(http, path, config, cases, modes, delay=3.0, retry_failed=False):
    state = checkpoint(path, config)
    kind = config["kind"]
    planned = set(state.get("planned", state["records"]))
    planned.update(mode + "/" + case["question_id"] for case in cases for mode in modes)
    state["planned"] = sorted(planned)
    session = {"reused": 0, "new": 0}
    state["sessions"].append(session)
    for case in cases:
        for mode in modes:
            key = mode + "/" + case["question_id"]
            old = state["records"].get(key)
            if old and not (retry_failed and old.get("error")):
                session["reused"] += 1
                continue
            if kind == "live" and session["new"]:
                time.sleep(delay)
            row = request(http, kind, case, mode, config["k"])
            if old:
                row["previous"] = old
            state["records"][key] = row
            session["new"] += 1
            state["requests"] += 1
            save(path, state)
            status = row.get("error") or row["response"]["status"]
            print(key, status, row["wall_ms"], flush=True)
            if row.get("error") in ("gemini_rate_limited","gemini_unavailable","gemini_timeout",
                                    "backend_unavailable","request_timeout","invalid_response") or row.get("http") == 429:
                print("Stopped at", key, status, flush=True)
                return state
    save(path, state)
    print("Session", session, flush=True)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["offline","retrieve","live","report"])
    parser.add_argument("--mode", choices=MODES, nargs="+", default=MODES)
    parser.add_argument("--dataset", choices=["main", "fresh", "v2"], default="main")
    parser.add_argument("--case", nargs="+")
    parser.add_argument("--category", nargs="+")
    parser.add_argument("--split", choices=["development","heldout"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--run", default="m7")
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", args.run) or (args.limit is not None and args.limit < 1):
        parser.error("Invalid run name or sample size")
    settings = get_settings()
    dataset = GOLD if args.dataset == "main" else ROOT / f"qa_{args.dataset}.json"
    data, chunks, plan, gold_hash = load(settings, dataset)
    directory = OUT / args.run
    if args.kind == "offline":
        print("Dataset valid:", len(data["cases"]), "questions; PDF revision", data["revision"])
        print("Splits:", dict(sorted(Counter(c["split"] for c in data["cases"]).items())))
        print("Categories:", dict(sorted(Counter(c["category"] for c in data["cases"]).items())))
        print("Live sample:", sum(bool(c["live"]) for c in data["cases"]))
        return
    if args.kind == "report":
        from evaluation.qa_metrics import report
        report(directory, data, chunks, plan, gold_hash)
        return
    cases = [c for c in data["cases"] if (args.kind != "live" or c["live"])
             and (not args.case or c["question_id"] in args.case)
             and (not args.category or c["category"] in args.category)
             and (not args.split or c["split"] == args.split)][:args.limit]
    if not cases:
        parser.error("No matching questions")
    config = dict(backend=settings.vector_backend, kind=args.kind, sha256=data["sha256"], gold=gold_hash, k=settings.final_top_k,
                  context=settings.max_context_tokens, qa_context=settings.qa_max_context_tokens,
                  model=settings.gemini_model, encoder=settings.embedding_revision,
                  temperature=settings.qa_temperature, output_cap=settings.qa_max_output_tokens,
                  endpoint=settings.backend_url, revision=data["revision"],
                  prompt_version="qa-1", retries=settings.qa_max_retries)
    with httpx.Client(base_url=settings.backend_url, trust_env=False, timeout=httpx.Timeout(150,connect=5)) as http:
        health = Health.model_validate(http.get("/health").json())
        if not (health.graph_ready and health.vector_index_ready and health.embedding_ready):
            raise RuntimeError("Backend retrieval resources unavailable")
        if args.kind == "live" and (health.gemini_model != MODEL or settings.gemini_model != MODEL):
            raise RuntimeError("Configured model unavailable or different from approved model")
        run(http, directory / (args.kind + ".json"), config, cases, args.mode, retry_failed=args.retry_failed)


if __name__ == "__main__":
    main()
