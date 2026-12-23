"""Public API response contracts."""

from typing import Literal

from pydantic import BaseModel


class ServiceInfo(BaseModel):
    name: str
    version: str
    docs: str = "/docs"
    health: str = "/health"


class Health(BaseModel):
    status: Literal["healthy", "degraded"]
    application: Literal["available"] = "available"
    neo4j: Literal["connected", "unavailable"]
