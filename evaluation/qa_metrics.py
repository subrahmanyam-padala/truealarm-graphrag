"""Aggregate only recorded observations. Preserve denominators and missing data."""

import csv
from math import ceil
from statistics import mean, median
from pathlib import Path
import json

from evaluation.qa_scorer import retrieval, score
from evaluation.qa_runner import MODES, save


def rate(n,d):
    return {"n":n, "d":d, "percent":round(100*n/d,2) if d else None}


def summary(cases, records, scores):
    rates = {}
    answered = [s for s in scores if s["expected"]=="answered"]
    evaluated = [s for s in answered if s["grade"] != "infrastructure_failure"]
    def count(items, grade):
        return sum(s["grade"] == grade for s in items)
    def subset(category):
        return [s for s in scores if s["category"]==category]
    def total(key):
        return sum(s[key] for s in scores)
    for key,grade in (("correctness","correct"),("partial","partial"),("incorrect_abstention","incorrect_abstention")):
        rates[key] = rate(count(evaluated,grade),len(evaluated))
    rates["coverage"] = rate(sum(s["status"]=="answered" for s in answered),
                             sum(c["expected_status"]=="answered" for c in cases))
    for category,grade in (("multihop","correct"),("unsupported","correct_abstention"),
                           ("ambiguity","correct"),("injection","correct_abstention")):
        items = subset(category)
        rates[category] = rate(count(items,grade),len(items))
    by_id = cases_by_id(cases)
    qualified = [s for s in evaluated if by_id[s["question_id"]]["required_qualifications"]]
    rates["qualification"] = rate(sum(s["status"]=="answered" and not s.get("qualifications")
                                       for s in qualified),len(qualified))
    for name,field,denominator in (("grounded","grounded","claims"),("validity","valid","citations"),
                                   ("support","supported","links"),("completeness","complete","claims")):
        rates[name] = rate(total(field),total(denominator))
    rates["unsupported_claims"] = rate(total("claims")-total("grounded"),total("claims"))
    diagnostics = [r.get("response",{}).get("diagnostics") or {} for r in records]
    perf = {}
    for title,key in (("retrieval","retrieval_time_ms"),("generation","generation_time_ms"),
                      ("total","total_time_ms"),("wall","wall_ms")):
        source = records if title=="wall" else diagnostics
        values = sorted(d[key] for d in source if d.get(key) is not None)
        perf[title] = dict(n=len(values), median=round(median(values),3) if values else None,
                           p95=values[ceil(.95*len(values))-1] if values else None)
    for name in ("input_tokens","output_tokens","attempts","regenerations"):
        values = [d[name] for d in diagnostics if d.get(name) is not None]
        perf[name] = dict(n=len(values),total=sum(values) if values else None)
    return dict(planned=len(cases),observed=len(records),rates=rates,performance=perf,
                grades={key:count(scores,key) for key in sorted({s["grade"] for s in scores})},
                provider_failures=sum(r.get("error","").startswith(("gemini_","provider_")) for r in records))


def cases_by_id(cases):
    return {case["question_id"]:case for case in cases}


def retrieval_summary(scores, records, k):
    summary = {}
    for key in ("hit","precision","recall","mrr","paths","complete","abstention","sku","qualifications"):
        values = [s[key] for s in scores if key in s]
        if values:
            summary[key] = {"mean":round(mean(values),6),"sum":round(sum(values),6),"n":len(values)}
    times = [r["response"]["diagnostics"]["retrieval_time_ms"] for r in records if "error" not in r]
    if times:
        summary["median_ms"] = round(median(times),3)
        summary["p95_ms"] = sorted(times)[ceil(.95*len(times))-1]
    summary["matched_ids"] = sum(s.get("matches",0) for s in scores)
    summary["gold_ids"] = sum(s.get("gold",0) for s in scores)
    summary["slots"] = k*sum("hit" in s for s in scores)
    summary["observed"] = len(records)
    summary["failures"] = sum("error" in r for r in records)
    summary["failure_rate"] = rate(summary["failures"], len(records))
    wall = sorted(r["wall_ms"] for r in records if "wall_ms" in r)
    if wall:
        summary["wall_median_ms"] = round(median(wall), 3)
        summary["wall_p95_ms"] = wall[ceil(.95*len(wall))-1]
    return summary


def report(directory, data, chunks, plan, gold_hash):
    cases = cases_by_id(data["cases"])
    def read(kind):
        path = directory/(kind+".json")
        if not path.exists():
            return {}
        stored = json.loads(path.read_bytes())
        if stored["config"]["gold"] != gold_hash:
            raise ValueError("Dataset changed")
        return stored["records"]
    ret, live = read("retrieve"),read("live")
    live_file = directory / "live.json"
    targets = json.loads(live_file.read_bytes()).get("planned") if live_file.exists() else None
    if not ret and not live:
        raise ValueError("No recorded results")
    k = json.loads((directory/"retrieve.json").read_bytes())["config"]["k"] if ret else 8
    metrics = {"retrieval":{}, "answers":{}, "scores":{}, "pending":[]}
    for mode in MODES:
        for split in ("all","heldout","development"):
            rows = [r for r in ret.values() if r["mode"]==mode and
                    (split=="all" or cases[r["question_id"]]["split"]==split)]
            results = [retrieval(cases[r["question_id"]],r,k) for r in rows]
            metrics["retrieval"][mode+"/"+split] = retrieval_summary(results,rows,k)
        planned = [c for c in cases.values() if targets is not None or (live and c["live"])]
        if targets is not None:
            planned = [c for c in planned if mode+"/"+c["question_id"] in targets]
        rows = [r for r in live.values() if r["mode"]==mode]
        scores = []
        for c in planned:
            key = mode+"/"+c["question_id"]
            if key not in live:
                metrics["pending"].append(key)
                continue
            record = ret.get(key,{}).get("response",{})
            retrieved = {e["evidence_id"] for e in record.get("evidence",[])}
            s = score(c,live[key],plan,chunks,retrieved)
            metrics["scores"][key] = s
            scores.append(s)
        metrics["answers"][mode] = summary(planned,rows,scores)
    save(directory/"qa_metrics.json",metrics)
    with (directory/"mode_comparison.csv").open("w",encoding="utf-8",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["mode","retrieval_n","hit","precision","recall","mrr","qa_n","correct","evaluated","coverage","validity","support"])
        for mode in MODES:
            r = metrics["retrieval"][mode+"/all"]
            a = metrics["answers"][mode]
            rates = a["rates"]
            writer.writerow([mode,r["observed"],*[r.get(key,{}).get("mean") for key in ("hit","precision","recall","mrr")],
                             a["observed"], rates["correctness"]["n"],rates["correctness"]["d"],
                             *[rates[key]["percent"] for key in ("coverage","validity","support")]])
    print("Recorded",len(ret),"retrieval and",len(live),"live responses. Pending:",len(metrics["pending"]))
    return metrics
