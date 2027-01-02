"""HTTP entry point for the TrueAlarm service."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.graph.connection import Neo4jConnection
from app.schemas import Health, ServiceInfo
from app.runtime import Runtime
from app.routes import router, service_error, invalid_request
from app.workspace import router as workspace_router
from app.qa.models import ServiceError
from fastapi.exceptions import RequestValidationError

logger = logging.getLogger("app.main")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
        )


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    application_logger = logging.getLogger("app")
    application_logger.handlers = [handler]
    application_logger.propagate = False
    application_logger.setLevel(level)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()

    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        configure_logging(config.log_level)
        api.state.graph = Neo4jConnection(config)
        runtime = Runtime(config, api.state.graph)
        api.state.runtime = runtime
        try:
            await asyncio.to_thread(runtime.start)
            logger.info("API started")
            yield
        finally:
            try:
                await asyncio.to_thread(runtime.close)
            finally:
                await asyncio.to_thread(api.state.graph.close)
            logger.info("API stopped")

    api = FastAPI(
        title=config.app_name,
        version="0.1.0",
        description="Cited answers, retrieval and bounded graph views for TrueAlarm.",
        lifespan=lifespan,
    )

    api.include_router(router)
    api.include_router(workspace_router)
    api.add_exception_handler(ServiceError, service_error)
    api.add_exception_handler(RequestValidationError, invalid_request)

    @api.exception_handler(Exception)
    async def internal_error(request: Request, error: Exception) -> JSONResponse:
        logger.error("Unhandled application error (%s)", type(error).__name__)
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    @api.get("/")
    def root() -> ServiceInfo:
        return ServiceInfo(name=api.title, version=api.version)

    @api.get("/health", responses={503: {"model": Health, "description": "Degraded"}})
    def health(response: Response) -> Health:
        response.headers["Cache-Control"] = "no-store"
        connected = api.state.graph.verify_connectivity()
        details = api.state.runtime.readiness(connected)
        if not connected:
            response.status_code = 503
        return Health(
            status="healthy" if connected else "degraded",
            neo4j="connected" if connected else "unavailable",
            **details,
        )

    return api


app = create_app()

if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        app,
        host=settings.app_host,
        port=settings.app_port,
        log_level=settings.log_level.lower(),
    )
