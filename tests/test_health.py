from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx
import pytest
from fastapi import FastAPI

from app.config import Settings
from app.main import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
def no_private_resources(monkeypatch):
    # Health contract tests simulate missing QA resources without loading the local model.
    monkeypatch.setattr("app.runtime.Runtime.start", lambda self: None)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@asynccontextmanager
async def client_for(
    api: FastAPI, *, raise_errors: bool = True
) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=raise_errors)
    async with api.router.lifespan_context(api):
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            yield client


async def test_service_metadata_and_docs() -> None:
    api = create_app(Settings(app_name="Test API"))
    async with client_for(api) as client:
        result = await client.get("/")
        assert result.status_code == 200
        assert result.json() == {
            "name": "Test API",
            "version": api.version,
            "docs": "/docs",
            "health": "/health",
        }
        assert (await client.get("/docs")).status_code == 200
        assert "/health" in (await client.get("/openapi.json")).json()["paths"]


@pytest.mark.parametrize(
    "connected, code, status, database",
    [(True, 200, "healthy", "connected"), (False, 503, "degraded", "unavailable")],
)
async def test_health_and_lifespan(
    connected: bool, code: int, status: str, database: str
) -> None:
    with patch("app.main.Neo4jConnection") as manager:
        graph = manager.return_value
        graph.verify_connectivity.return_value = connected
        async with client_for(create_app(Settings())) as client:
            result = await client.get("/health")
            assert result.status_code == code
            body = result.json()
            assert body["qa_ready"] is False
            assert body["gemini_configured"] is False
            assert {key: body[key] for key in ("status", "application", "neo4j")} == {
                "status": status,
                "application": "available",
                "neo4j": database,
            }
            assert (await client.get("/")).status_code == 200
            graph.verify_connectivity.assert_called_once()
            graph.close.assert_not_called()
        graph.close.assert_called_once()


async def test_unexpected_failure_is_generic_and_still_closes() -> None:
    with patch("app.main.Neo4jConnection") as manager:
        graph = manager.return_value
        graph.verify_connectivity.side_effect = RuntimeError("internal details")
        async with client_for(create_app(Settings()), raise_errors=False) as client:
            result = await client.get("/health")
            assert result.status_code == 500
            assert result.json() == {"detail": "Internal server error"}
        graph.close.assert_called_once()
