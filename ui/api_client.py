"""Local FastAPI boundary. One request per explicit action, including failures."""

import httpx
from pydantic import ValidationError

from app.qa.models import AnswerResponse, AnswerStatus
from app.retrieval.models import RetrievalResult
from app.schemas import Health, Subgraph


class ApiError(Exception):
    """Only fixed, user-facing messages can reach the UI."""


MESSAGES = {
    "gemini_rate_limited": "Gemini's request limit was reached. Retry later.",
    "gemini_timeout": "Gemini timed out. Try again later.",
    "gemini_unconfigured": "Gemini is not configured on the backend.",
    "gemini_authentication": "Gemini authentication failed. Check backend configuration.",
    "model_unavailable": "The configured model is unavailable.",
    "graph_unavailable_or_stale": "The graph is unavailable. Check Neo4j and refresh status.",
    "index_unavailable_or_stale": "The vector index is missing or out of date.",
    "embedding_unavailable": "The embedding model is unavailable.",
    "source_unavailable_or_stale": "The source data is missing or out of date.",
    "claim_validation_failed": "The answer failed evidence validation. You can retry.",
    "capacity_exceeded": "The backend is busy. Try again later.",
    "invalid_sku": "Enter a valid SKU such as 4098-9791.",
    "question_too_long": "Shorten the question and try again.",
    "invalid_request": "Check the question and selected options.",
    "retrieval_failed": "Retrieval failed. Check system readiness.",
}


def message(code):
    return MESSAGES.get(code, "The service could not complete this request.")


class Client:
    def __init__(self, settings, transport=None):
        self.url = (settings.backend_base_url or settings.backend_url).rstrip("/")
        self.timeout = httpx.Timeout(settings.ui_request_timeout_seconds, connect=5)
        self.transport = transport

    def _request(self, path, schema, **kwargs):
        try:
            with httpx.Client(timeout=self.timeout, trust_env=False, transport=self.transport) as http:
                response = http.request("POST" if "json" in kwargs else "GET", self.url + path, **kwargs)
        except httpx.TimeoutException:
            raise ApiError("The backend timed out. Retry when ready.") from None
        except httpx.HTTPError:
            raise ApiError("Backend unavailable. Start FastAPI and refresh status.") from None
        code = response.status_code
        if code == 429:
            raise ApiError(message("gemini_rate_limited"))
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError
            if code != 200 and "detail" in data:
                raise ApiError(message(data["detail"]))
            if code != 200 and not (code == 503 and schema is Health or
                                    code in (502, 503) and schema is AnswerResponse):
                raise ApiError("The backend could not complete this request.")
            result = schema.model_validate(data)
            if schema in (AnswerResponse, RetrievalResult):
                for path in result.graph_paths:
                    if any(len(group) != len(path.nodes) - 1 for group in
                           (path.predicates, path.fact_ids, path.evidence_ids)):
                        raise ValueError
                    if not all(path.evidence_ids):
                        raise ValueError
            if schema is AnswerResponse:
                failed = result.status == AnswerStatus.FAILED
                if failed != (code != 200) or (failed and (result.claims or result.citations or result.graph_paths)):
                    raise ValueError
                if result.status in (AnswerStatus.ANSWERED, AnswerStatus.AMBIGUOUS, AnswerStatus.CONFLICT) and (
                    result.validation != "passed" or not result.claims or not result.citations
                ):
                    raise ValueError
                if result.status == AnswerStatus.INSUFFICIENT and (result.claims or result.citations or result.graph_paths):
                    raise ValueError
                if not result.answer.strip():
                    raise ValueError
                for path in result.graph_paths:
                    if not {ref for refs in path.evidence_ids for ref in refs} <= {
                        c.evidence_id for c in result.citations
                    }:
                        raise ValueError
                if {ref for claim in result.claims for ref in claim.evidence_ids} != {
                    c.evidence_id for c in result.citations
                }:
                    raise ValueError
            return result
        except (ValueError, TypeError, ValidationError):
            raise ApiError("The backend returned an invalid response.") from None

    def health(self):
        return self._request("/health", Health)

    def ask(self, question, mode):
        result = self._request("/ask", AnswerResponse, json={"question": question, "mode": mode})
        if result.question != question or result.retrieval_mode != mode:
            raise ApiError("The answer did not match the request.")
        return result

    def retrieve(self, question, mode):
        result = self._request("/retrieve", RetrievalResult, json={"query": question, "mode": mode})
        if result.query != question or result.mode != mode:
            raise ApiError("The retrieval result did not match the request.")
        return result

    def graph(self, sku, nodes, edges):
        params = {"node_limit": nodes, "edge_limit": edges}
        if sku:
            params["sku"] = sku
        graph = self._request("/graph", Subgraph, params=params)
        ids = {n.canonical_id for n in graph.nodes}
        if len(graph.nodes) > nodes or len(graph.edges) > edges or any(
            e.subject not in ids or e.object not in ids for e in graph.edges
        ):
            raise ApiError("The graph contains invalid endpoints or exceeds the requested limits.")
        return graph
