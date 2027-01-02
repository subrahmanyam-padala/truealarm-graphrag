"""Stateless orchestration. No unvalidated provider text is returned."""

import re
from time import perf_counter

from app.extraction.normalizer import clean
from app.retrieval.models import RetrievalRequest
from .models import (
    AnswerDiagnostics,
    AnswerResponse,
    AnswerStatus as Status,
    InvalidDraft,
    ServiceError,
)
from .prompts import VERSION
from .grounding import prepare, INJECTION, IMAGE
from .answer_validator import validate


def elapsed(start):
    return round((perf_counter() - start) * 1000, 3)


class AnswerService:
    def __init__(self, settings, engine, generator=None):
        self.settings = settings
        self.engine = engine
        self.generator = generator
        self.generator_error = "gemini_unconfigured"

    def ask(self, request, check=None, initialize=None):
        start = perf_counter()
        q = request.question
        mode = request.mode or self.settings.retrieval_mode
        d = AnswerDiagnostics(prompt_version=VERSION)

        def finish(status, text, **kwargs):
            d.total_time_ms = elapsed(start)
            return AnswerResponse(
                question=q,
                status=status,
                retrieval_mode=mode,
                answer=text,
                diagnostics=d if self.settings.qa_enable_diagnostics else None,
                **kwargs,
            )

        def abstain(reason):
            return finish(
                Status.INSUFFICIENT,
                "The requested information is not specified in the supplied datasheet evidence.",
                validation="abstained",
                warnings=[reason],
            )

        if INJECTION.search(clean(q)):
            return abstain(
                "Instructions to override grounding or disclose protected information are not accepted."
            )
        if IMAGE.search(q):
            return abstain("Image-only details are unavailable in extracted text.")
        if check:
            check(mode)
        result = self.engine.retrieve(RetrievalRequest(query=q, mode=mode))
        d.retrieval_time_ms = result.diagnostics.retrieval_time_ms
        if result.status == "retrieval_failed":
            raise ServiceError("retrieval_failed")
        if result.status == "insufficient_evidence":
            if (
                re.search(r"\b(price|pricing|cost)\b", q, re.I)
                and len(result.query_analysis.products) == 1
            ):
                return finish(
                    Status.INSUFFICIENT,
                    f"The price of {result.query_analysis.products[0]} is not specified in the supplied datasheet.",
                    validation="abstained",
                )
            return abstain("No sufficient support for this request.")
        before = perf_counter()
        grounding = prepare(self.engine, result)
        d.validation_time_ms = elapsed(before)
        if grounding is None:
            return abstain("No complete, trusted citation group could be established.")
        content = grounding.content(self.settings.qa_max_context_tokens)
        if initialize and not self.generator:
            initialize(mode)
        if not self.generator:
            raise ServiceError(self.generator_error)
        for attempt in range(2):
            d.regenerations = attempt
            try:
                draft = self.generator.generate(content, d, repair=bool(attempt))
                before = perf_counter()
                try:
                    claims, citations, paths, warnings = validate(draft, grounding)
                finally:
                    d.validation_time_ms = round(
                        d.validation_time_ms + elapsed(before), 3
                    )
                if not claims:
                    return abstain("The supplied evidence did not establish an answer.")
                answer = " ".join(c.text for c in claims)
                if grounding.status == Status.AMBIGUOUS:
                    answer += (
                        " The identifiers differ. The datasheet does not establish that they are interchangeable."
                        if len(claims) > 1
                        else " This example is unconfirmed."
                    )
                elif grounding.status == Status.CONFLICT:
                    answer += (
                        " The statements conflict. Check their conditions separately."
                    )
                # Qualifications are part of the human-readable answer, including when
                # the selected wording alone would omit a restriction or footnote.
                for warning in warnings:
                    note = warning.lstrip("• ").rstrip(".")
                    if note.casefold() not in answer.casefold():
                        answer += "\n" + note + "."
                return finish(
                    grounding.status,
                    answer,
                    claims=claims,
                    citations=citations,
                    graph_paths=paths,
                    warnings=warnings,
                    validation="passed",
                )
            except InvalidDraft:
                if attempt == 0:
                    continue
                code = "claim_validation_failed"
            except ServiceError as exc:
                code = exc.code
            return finish(
                Status.FAILED,
                "A validated answer could not be generated.",
                error_code=code,
                validation="failed",
            )


def http_status(result):
    if result.status != Status.FAILED:
        return 200
    return (
        502
        if result.error_code
        in ("claim_validation_failed", "provider_rejected_request", "provider_error")
        else 503
    )
