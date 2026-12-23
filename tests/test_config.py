import pytest
from pydantic import ValidationError

from app.config import ROOT, Settings


def test_defaults_without_dotenv_or_credentials() -> None:
    config = Settings()
    assert config.app_name == "TrueAlarm GraphRAG"
    assert config.app_env == "development"
    assert config.backend_url == "http://127.0.0.1:8000"
    assert config.log_level == "INFO"
    assert config.neo4j_uri == "bolt://localhost:7687"
    assert config.neo4j_database == config.neo4j_username == "neo4j"
    assert not config.neo4j_password.get_secret_value()
    assert not config.gemini_api_key.get_secret_value()
    assert not config.gemini_model
    assert config.data_dir == ROOT / "data"
    assert config.pdf_path == ROOT / "data/raw/1-S4098-0019.pdf"


def test_dotenv_and_environment_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_PORT", "9123")
    config = Settings(_env_file=ROOT / ".env.example")
    assert config.neo4j_password.get_secret_value() == "replace_with_local_password"
    assert config.app_port == 9123


def test_secret_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("NEO4J_PASSWORD", "GEMINI_API_KEY"):
        monkeypatch.setenv(key, "sensitive-test-value")
    settings = Settings()
    assert "sensitive-test-value" not in repr(settings)
    assert "sensitive-test-value" not in settings.model_dump_json()


@pytest.mark.parametrize("port", [0, 65536])
def test_invalid_port(port: int) -> None:
    with pytest.raises(ValidationError):
        Settings(app_port=port)


@pytest.mark.parametrize("uri", ["http://localhost:7474", "bolt://a:private@localhost"])
def test_reject_invalid_server_uri(uri: str) -> None:
    with pytest.raises(ValidationError) as exc:
        Settings(neo4j_uri=uri)
    assert "private" not in str(exc.value)
