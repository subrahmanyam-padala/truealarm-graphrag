"""Synchronous FastAPI handlers run in the worker pool, inside a shared capacity limit."""

from typing import Annotated
from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.extraction.normalizer import sku as normalize_sku
from app.qa.models import AnswerResponse, QuestionRequest, ServiceError
from app.qa.service import http_status
from app.retrieval.models import RetrievalRequest, RetrievalResult, RetrievalMode
from app.schemas import Subgraph, GraphNode

router = APIRouter()


async def service_error(request: Request, exc: ServiceError):
    return JSONResponse({"detail": exc.code}, status_code=exc.http_status)


async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail": "invalid_request"}, status_code=422)


def validate_length(runtime, text):
    if len(text) > runtime.settings.qa_max_question_length:
        raise ServiceError("question_too_long", 422)


@router.post(
    "/ask",
    responses={
        502: {"description": "Invalid provider output"},
        503: {"description": "Dependency unavailable"},
    },
)
def ask(body: QuestionRequest, request: Request, response: Response) -> AnswerResponse:
    runtime = request.app.state.runtime
    validate_length(runtime, body.question)
    with runtime.slot():
        result = runtime.service.ask(body, check=runtime.check)
    response.status_code = http_status(result)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/retrieve", responses={503: {"description": "Retrieval unavailable"}})
def retrieve(body: RetrievalRequest, request: Request) -> RetrievalResult:
    runtime = request.app.state.runtime
    validate_length(runtime, body.query)
    with runtime.slot():
        runtime.check(body.mode or runtime.settings.retrieval_mode)
        result = runtime.engine.retrieve(body)
        if result.status == "retrieval_failed":
            raise ServiceError("retrieval_failed")
        return result


@router.get("/graph", responses={503: {"description": "Graph unavailable"}})
def graph(
    request: Request,
    sku: Annotated[str | None, Query(max_length=32)] = None,
    node_limit: Annotated[int, Query(ge=1, le=100)] = 30,
    edge_limit: Annotated[int, Query(ge=1, le=100)] = 40,
) -> Subgraph:
    runtime = request.app.state.runtime
    try:
        root = normalize_sku(sku) if sku is not None else None
    except ValueError:
        raise ServiceError("invalid_sku", 422) from None
    with runtime.slot():
        runtime.check(RetrievalMode.GRAPH)
        graph = runtime.engine.graph
        ids = {}
        edges = []
        if root:
            if root not in graph.entities:
                return Subgraph(nodes=[], edges=[])
            ids[root] = None
        for fact in graph.facts.values():
            if root and root not in (fact.subject, fact.object):
                continue
            if len(set(ids) | {fact.subject, fact.object}) > node_limit:
                continue
            ids[fact.subject] = ids[fact.object] = None
            edges.append(fact)
            if len(edges) == edge_limit:
                break
        return Subgraph(
            nodes=[GraphNode(**graph.entities[k].model_dump()) for k in ids],
            edges=edges,
        )
