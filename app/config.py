"""Shared, project-relative application configuration."""

from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
        hide_input_in_errors=True,
        frozen=True,
    )

    app_name: str = Field("TrueAlarm GraphRAG", min_length=1)
    app_env: str = Field("development", min_length=1)
    app_host: str = "127.0.0.1"
    app_port: int = Field(8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = Field("neo4j", min_length=1)
    neo4j_password: SecretStr = SecretStr("")
    neo4j_database: str = Field("neo4j", min_length=1)

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    data_dir: Path = Path("data")
    pdf_path: Path = Path("data/raw/1-S4098-0019.pdf")

    @field_validator("data_dir", "pdf_path")
    @classmethod
    def absolute_path(cls, value: Path) -> Path:
        return (ROOT / value).resolve()

    @field_validator("app_host")
    @classmethod
    def validate_host(cls, value: str) -> str:
        return value if value == "localhost" else str(ip_address(value))

    @field_validator("neo4j_uri")
    @classmethod
    def validate_uri(cls, value: str) -> str:
        uri = urlsplit(value)
        schemes = {"bolt", "bolt+s", "bolt+ssc", "neo4j", "neo4j+s", "neo4j+ssc"}
        if (
            uri.scheme not in schemes
            or not uri.hostname
            or uri.username is not None
            or uri.path not in ("", "/")
            or uri.query
            or uri.fragment
            or uri.port == 0
        ):
            raise ValueError("Use a Neo4j server URI without credentials")
        return value

    @property
    def backend_url(self) -> str:
        host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(self.app_host, self.app_host)
        if ":" in host:
            host = f"[{host}]"
        return f"http://{host}:{self.app_port}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
