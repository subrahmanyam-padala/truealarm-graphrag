from contextlib import asynccontextmanager
from unittest.mock import patch
import httpx
import pytest
from app.config import Settings
from app.main import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def client(api):
    async with api.router.lifespan_context(api):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api), base_url="http://test"
        ) as c:
            yield c


async def test_routes_validation_retrieval_and_limits(monkeypatch):
    monkeypatch.setattr("app.runtime.Runtime.start", lambda self: None)
    with patch("app.main.Neo4jConnection") as db:
        db.return_value.verify_connectivity.return_value = True
        api = create_app(Settings())
        async with client(api) as c:
            assert (await c.get("/")).status_code == 200
            assert (await c.get("/docs")).status_code == 200
            assert (
                await c.post("/ask", json={"question": " ", "mode": "hybrid"})
            ).status_code == 422
            assert (
                await c.post("/ask", json={"question": "x", "mode": "bad"})
            ).status_code == 422
            assert (
                await c.post("/ask", json={"question": "x" * 1001})
            ).status_code == 422
            graph = await c.get("/graph?sku=bad")
            assert graph.status_code == 422 and graph.json() == {
                "detail": "invalid_sku"
            }
            assert (await c.get("/graph?node_limit=101")).status_code == 422
            ask = await c.post(
                "/ask", json={"question": "What is humidity?", "mode": "hybrid"}
            )
            assert ask.status_code == 503 and ask.json() == {
                "detail": "source_unavailable_or_stale"
            }


async def test_neo4j_outage_readiness(monkeypatch):
    monkeypatch.setattr("app.runtime.Runtime.start", lambda self: None)
    with patch("app.main.Neo4jConnection") as db:
        db.return_value.verify_connectivity.return_value = False
        async with client(create_app(Settings())) as c:
            r = await c.get("/health")
            assert r.status_code == 503 and r.json()["graph_ready"] is False
