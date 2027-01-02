"""Shared, project-relative application configuration."""

from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env.v2",
        env_file_encoding="utf-8-sig",
        extra="ignore",
        hide_input_in_errors=True,
        frozen=True,
    )

    app_name: str = Field("TrueAlarm GraphRAG", min_length=1)
    app_env: str = Field("development", min_length=1)
    app_host: str = "127.0.0.1"
    app_port: int = Field(8000, ge=1, le=65535)
    backend_base_url: str | None = None
    ui_request_timeout_seconds: int = Field(120, ge=1, le=600)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = Field("neo4j", min_length=1)
    neo4j_password: SecretStr = Field(
        SecretStr(""), validation_alias=AliasChoices(
            "V2_NEO4J_PASSWORD", "NEO4J_PASSWORD", "neo4j_password"
        )
    )
    neo4j_database: str = Field("neo4j", min_length=1)

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    qa_max_question_length: int = Field(1000, ge=1, le=1000)
    qa_max_context_tokens: int = Field(4000, ge=256, le=16000)
    qa_max_output_tokens: int = Field(1200, ge=128, le=4096)
    qa_temperature: float = Field(0.1, ge=0, le=1)
    qa_request_timeout_seconds: int = Field(60, ge=1, le=120)
    qa_max_retries: int = Field(2, ge=0, le=3)
    qa_max_concurrent_requests: int = Field(2, ge=1, le=8)
    qa_enable_diagnostics: bool = True
    embedding_model: str = Field(
        "sentence-transformers/all-MiniLM-L6-v2", pattern=r"^[\w-]+/[\w.-]+$"
    )
    embedding_revision: str = Field(
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41", pattern=r"^[a-f0-9]{40}$"
    )
    embedding_device: Literal["cpu", "cuda"] = "cpu"
    embedding_batch_size: int = Field(16, ge=1, le=128)
    retrieval_mode: Literal["hybrid", "graph", "vector", "keyword"] = "hybrid"
    vector_top_k: int = Field(10, ge=1, le=100)
    keyword_top_k: int = Field(10, ge=1, le=100)
    graph_max_hops: int = Field(2, ge=1, le=2)
    graph_max_paths: int = Field(30, ge=1, le=100)
    final_top_k: int = Field(8, ge=1, le=100)
    rrf_k: int = Field(60, ge=1, le=1000)
    max_context_tokens: int = Field(4000, ge=128, le=64000)

    data_dir: Path = Path("data")
    vector_backend: Literal["neo4j", "numpy"] = "neo4j"
    model_cache_dir: Path = ROOT / "data/models"
    pdf_path: Path = Path("data/raw/1-S4098-0019.pdf")

    @field_validator("data_dir", "pdf_path", "model_cache_dir")
    @classmethod
    def absolute_path(cls, value: Path) -> Path:
        return (ROOT / value).resolve()

    @field_validator("app_host")
    @classmethod
    def validate_host(cls, value: str) -> str:
        return value if value == "localhost" else str(ip_address(value))

    @field_validator("backend_base_url")
    @classmethod
    def validate_backend(cls, value: str | None) -> str | None:
        if not value:
            return None
        url = urlsplit(value)
        if (url.scheme not in ("http", "https") or not url.hostname
                or url.username is not None or url.port == 0
                or url.query or url.fragment or url.path not in ("", "/")):
            raise ValueError("Use an HTTP service URL without credentials")
        return value.rstrip("/")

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

    def require_v2(self):
        if (self.neo4j_uri != "bolt://127.0.0.1:7688"
                or self.data_dir != ROOT / "data/v2"
                or self.app_port != 8001 or self.backend_url != "http://127.0.0.1:8001"
                or self.backend_base_url not in (None, self.backend_url)):
            raise ValueError("V2 requires local Bolt 7688, API 8001 and data/v2")


@lru_cache
def get_settings() -> Settings:
    # Never read the V1 dotenv file.
    if Settings.model_config["env_file"] is None:
        return Settings()
    config = Settings(_env_file=(ROOT / ".env.v2.example", ROOT / ".env.v2"))
    config.require_v2()
    if config.neo4j_password.get_secret_value() in ("", "replace_with_local_password"):
        raise ValueError("Set V2_NEO4J_PASSWORD in .env.v2")
    return config
