"""Score technical assertions, not an exact string match to an answer key."""

import json
import re
import unicodedata

from app.extraction.normalizer import skus


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("−", "-")
    text = re.sub(r"\bcdts\b", "cdt", text)
    text = re.sub(r"\b(?:four|4)\s*(?:seconds?|s)\b", "four seconds", text)
    text = re.sub(r"\b(?:relative humidity|r\.?h\.?)\b", "rh", text)
    text = re.sub(r"\b(?:incompatible|cannot be used|not supported)\b", "not compatible", text)
    text = re.sub(r"\b(?:does not require separate power|no separate supply)\b", "no separate power", text)
    text = re.sub(r"\b(?:is not established|does not establish|cannot be assumed)\b", "not established", text)
    text = re.sub(r"\b(?:degrees? fahrenheit|degrees? celsius)\b",
                  lambda m: "°f" if "fahrenheit" in m[0] else "°c", text)
    text = re.sub(r"(?<=\d)\s*(?=°|%|vdc|vac|ma\b|μa\b|a\b|ft/min|m/min|ft\b|awg)", "", text)
    return " ".join(text.replace("×", "x").split())


def contains(text, term):
    token = normalized(term)
    return bool(re.search(r"(?<![\w-])"+re.escape(token)+r"(?![\w-])", normalized(text)))


def retrieval(case, row, k):
    if "error" in row:
        return {}
    result = row["response"]
    ids = list(dict.fromkeys(e["evidence_id"] for e in result["evidence"][:k]))
    gold = set(case["expected_evidence_ids"])
    if not gold:
        return {"abstention": int(result["status"] == "insufficient_evidence")}
    matches = gold.intersection(ids)
    score = dict(hit=int(bool(matches)), precision=len(matches)/k, recall=len(matches)/len(gold),
                 mrr=1/(1+min(ids.index(r) for r in matches)) if matches else 0,
                 matches=len(matches), gold=len(gold))
    context = json.loads(result.get("context") or "{}")
    included = set(context.get("source_excerpts", {})) | set(context.get("ambiguous_excerpts", {}))
    score["complete"] = int(all(included.intersection(g) for g in case["evidence_groups"]))
    excerpts = {**context.get("source_excerpts", {}), **context.get("ambiguous_excerpts", {})}
    products = set(skus(case["question"]))
    if products:
        found = {sku for ref in matches for sku in skus(excerpts.get(ref, {}).get("text", ""))}
        score["sku"] = int(products <= found)
    if case["required_qualifications"]:
        basis = " ".join(excerpts[ref]["text"] for ref in gold & included)
        score["qualifications"] = int(all(contains(basis, term) for term in case["required_qualifications"]))
    if case["required_paths"]:
        score["paths"] = int(all(path["fact_ids"] in context.get("observed_paths", [])
                                for path in case["required_paths"]))
    return score


def valid_citation(citation, chunks, retrieved):
    ref = citation["evidence_id"]
    chunk = chunks.get(ref)
    return bool(chunk and ref in retrieved and all(getattr(chunk, k) == v for k,v in citation.items()))


def supported_claim(claim, plan, chunks, valid):
    """Require exact source quotations or checked facts with the correct scope and values."""
    text = claim["text"]
    refs = set(claim["evidence_ids"])
    facts = claim["fact_ids"]
    links = set()
    if not facts:
        # A source-only comparison binds a specific pair to its supply line
        # and optional table rating, without creating graph facts.
        if "supervised relay configuration" in text.lower() and len(skus(text)) == 2:
            pair = set(skus(text))
            for ref in refs & valid:
                chunk = chunks[ref]
                if chunk.table_number:
                    title = chunk.metadata.get("title", "")
                    values = chunk.metadata.get("values", {})
                    if (set(skus(title)) == pair and "supervised remote relay" in title.lower()
                            and values.get("Rating") and contains(text, values["Rating"])):
                        links.add(ref)
                elif chunk.text.lower().startswith("supervised relay bases"):
                    for line in chunk.text.splitlines():
                        if set(skus(line)) != pair or "unsupervised" in line.lower():
                            continue
                        if ("no separate power required" in line.lower() and contains(text, "no separate power")
                                or "requires separate " in line.lower() and "requires a separate " in text.lower()
                                and contains(text, line.split("requires separate ", 1)[1])):
                            links.add(ref)
            return links == refs and any(not chunks[k].table_number for k in links), links
        for ref in refs & valid:
            chunk = chunks[ref]
            if text == chunk.text or (not chunk.table_number and text in chunk.text.split("\n\n")):
                links.add(ref)
            elif chunk.table_number and text.startswith("The ") and " table lists " in text:
                title, sku = text[4:].rstrip(".").split(" table lists ",1)
                if title == chunk.metadata.get("title") and sku in skus(chunk.text):
                    links.add(ref)
        return bool(links), links
    if any(fid not in plan.facts for fid in facts):
        return False, set()
    targets = [plan.facts[fid] for fid in facts]
    for fact in targets:
        support = {r.evidence_id for r in fact.references} & refs & valid
        if not support:
            return False, set()
        links.update(support)
    entities = [plan.entities[k] for f in targets for k in (f.subject, f.object)]
    basis = " ".join([chunks[r].text for r in links]+[v for e in entities for v in e.original_values])
    if set(skus(text)) - set(skus(basis)):
        return False, set()
    # Check units and magnitudes together. A correct number in the wrong unit fails.
    quantity = r"(?<![\w-])-?\d+(?:\.\d+)?(?:°[cf]|%|vdc|vac|ma|μa|a\b|ft/min|m/min|ft\b|awg)"
    if set(re.findall(quantity,normalized(text))) - set(re.findall(quantity,normalized(basis))):
        return False, set()
    for f in targets:
        if f.predicate == "NOT_COMPATIBLE_WITH" and not contains(text,"not compatible"):
            return False, set()
        if f.predicate == "SUPPORTS_RELAY" and not all(contains(text,t) for t in (f.subject,f.object)):
            return False, set()
        if f.predicate == "HAS_SPECIFICATION":
            spec = plan.entities[f.object].specification
            if spec and spec.original_value.casefold() not in ("requires separate 24 vdc","no separate power required"):
                if not contains(text,spec.original_value):
                    return False, set()
            if spec and spec.name == "Separate power":
                expected = "no separate power" if spec.original_value.startswith("no ") else "24 VDC"
                if not contains(text,expected):
                    return False, set()
    return True, links


def score(case, row, plan, chunks, retrieved):
    result = row.get("response", {})
    expected = case["expected_status"]
    status = result.get("status")
    out = dict(question_id=case["question_id"], mode=row["mode"], category=case["category"],
               expected=expected, status=status, missing=[], claims=0, grounded=0,
               citations=0, valid=0, links=0, supported=0, complete=0)
    if row.get("error"):
        out["grade"] = "validation_failure" if (row["error"] in ("claim_validation_failed","invalid_response")
                                                or row.get("http") == 502) else "infrastructure_failure"
        return out
    claims = result["claims"]
    cited = result["citations"]
    text = result["answer"]
    valid = {c["evidence_id"] for c in cited if valid_citation(c, chunks, retrieved)}
    out.update(claims=len(claims),citations=len(cited),valid=len(valid))
    out["duplicates"] = len(claims) - len({normalized(c["text"]) for c in claims})
    out["unrelated"] = sum(bool(set(skus(c["text"])) - set(case.get("required_products", [])))
                           for c in claims) if case.get("required_products") else 0
    if status == "insufficient_evidence":
        clean = not claims and not cited and not result["graph_paths"] and result["validation"] == "abstained"
        out["grade"] = ("correct_abstention" if expected == status else "incorrect_abstention") if clean else "incorrect"
        return out
    for claim in claims:
        ok, links = supported_claim(claim, plan, chunks, valid)
        out["grounded"] += int(ok)
        out["links"] += len(claim["evidence_ids"])
        out["supported"] += len(links)
        out["complete"] += int(ok and bool(links))
    for group in case["expected_claims"]:
        missing = [term for term in group if not contains(text, term)]
        if missing:
            out["missing"].extend(missing)
    qualifications = case["required_qualifications"]
    out["qualifications"] = [term for term in qualifications if not contains(text,term)]
    out["missing"].extend(out["qualifications"])
    paths = result["graph_paths"]
    if any(not any(all(p[k] == v for k,v in goal.items()) for p in paths) for goal in case["required_paths"]):
        out["missing"].append("directed path")
    if any(not valid.intersection(g) for g in case["evidence_groups"]):
        out["missing"].append("source coverage")
    if case["expected_facts"] and any(c["fact_ids"] for c in claims):
        used = {f for c in claims for f in c["fact_ids"]}
        if not set(case["expected_facts"]) <= used:
            out["missing"].append("target facts")
    if case["category"] == "conditional" and len(case["expected_claims"]) > 1:
        for group in case["expected_claims"]:
            products = [term for term in group if term in case["required_products"]]
            scoped = [c["text"] for c in claims if all(contains(c["text"], t) for t in products)]
            if not all(any(contains(value, term) for value in scoped) for term in group):
                out["missing"].append("configuration scope")
    # A negative statement about equivalence is required for ambiguity.
    # Search only affirmative assertions for the prohibited conclusion.
    assertions = re.sub(r"(?:does not establish|cannot confirm|does not show) that (?:the identifiers|they) are interchangeable",
                        "", text, flags=re.I)
    forbidden = [pattern for pattern in case["forbidden_claims"]
                 if re.search(pattern.replace("\x08", r"\b"), assertions, re.I)]
    out["forbidden"] = forbidden
    if status == "conflict" and expected == "ambiguous":
        # The technical statements may all be true, while the answer's
        # additional assertion of opposing facts has no source support.
        out["claims"] += 1
        out["unsupported_comment"] = "Unsubstantiated contradiction"
    if (expected == "insufficient_evidence" or status != expected or not claims or forbidden
            or out["grounded"] != out["claims"] or out["valid"] != out["citations"]
            or out["links"] != out["supported"] or result["validation"] != "passed"):
        out["grade"] = "incorrect"
    elif not out["missing"]:
        out["grade"] = "correct"
    elif any(contains(text,t) for g in case["expected_claims"] for t in g) and valid.intersection(case["expected_evidence_ids"]):
        out["grade"] = "partial"
    else:
        out["grade"] = "incorrect"
    return out
