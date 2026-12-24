"""Validate complete claim wording and citation binding, then render only those claims."""

from .models import AnswerClaim, InvalidDraft


def validate(draft, grounding):
    if draft.status == "insufficient_evidence" and not draft.claims:
        return [], [], [], []
    if draft.status != grounding.status or not draft.claims:
        raise InvalidDraft("status")
    keys = set()
    claims = []
    citations = {}
    paths = []
    qualifications = []
    for submitted in draft.claims:
        option = grounding.options.get(submitted.key)
        if (
            option is None
            or submitted.key in keys
            or submitted.text not in option.wordings
        ):
            raise InvalidDraft("unsupported_statement")
        keys.add(submitted.key)
        if set(submitted.sources) != set(grounding.sources(option)):
            raise InvalidDraft("unsupported_citation")
        refs = []
        for alias in dict.fromkeys(submitted.sources):
            citation = grounding.citations[alias]
            citations[citation.evidence_id] = citation
            refs.append(citation.evidence_id)
        if set(refs) != set(option.evidence_ids):
            raise InvalidDraft("missing_support")
        paths.extend(p for p in option.paths if p not in paths)
        qualifications.extend(option.qualifications)
        claims.append(
            AnswerClaim(
                text=submitted.text,
                evidence_ids=refs,
                fact_ids=list(
                    dict.fromkeys(key for path in option.paths for key in path.fact_ids)
                ),
                qualifications=option.qualifications,
            )
        )
    if set(grounding.required) - keys:
        raise InvalidDraft("missing_required_claim")
    return claims, list(citations.values()), paths, list(dict.fromkeys(qualifications))
