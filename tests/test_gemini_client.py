import os
from pathlib import Path
from unittest.mock import Mock

import pytest
from google.genai import errors
from pydantic import SecretStr, ValidationError

from app.config import Settings
from app.extraction.gemini_client import GeminiClient, ExtractionError
from app.extraction.pipeline import enrich, review
from app.extraction.prompts import Proposal
from app.graph.models import GraphBuildReport
from tests.graph_fixtures import example, chunk


def mock_client(path: Path, model: str = "Example") -> GeminiClient:
    sdk = Mock()
    offered = Mock()
    offered.name = "models/example"
    offered.display_name = "Example"
    offered.supported_actions = ["generateContent"]
    sdk.models.list.return_value = [offered]
    settings = Settings(gemini_model=model, gemini_api_key=SecretStr("fixture"))
    return GeminiClient(settings, path, sdk=sdk, sleep=Mock())


def test_rate_limit_malformed_then_cache(tmp_path: Path) -> None:
    client = mock_client(tmp_path)
    call = client.sdk.models.generate_content
    call.side_effect = [
        errors.ClientError(429, {"error": {"message": "limited"}}),
        Mock(text='{"results":[]}'),
        Mock(text='{"results":[{"index":0,"claims":[]}]}'),
    ]
    assert client.extract(["one"]) == {"one": []}
    assert client.extract(["one"]) == {"one": []}
    assert call.call_count == 3 and client.hits == 1
    assert client.sleep.call_count == 2
    assert call.call_args.kwargs["model"] == "example"
    assert "fixture" not in call.call_args.kwargs["contents"]


def test_model_must_be_confirmed(tmp_path: Path) -> None:
    with pytest.raises(ExtractionError, match="unavailable"):
        mock_client(tmp_path, "unknown")


def test_failed_evidence_is_reported_not_cached(tmp_path: Path) -> None:
    client = mock_client(tmp_path)
    client.sdk.models.generate_content.side_effect = TimeoutError("private details")
    plan = example(
        chunk("1000-0001 sensor provides an additional 99°F set point. " * 2)
    )
    report = GraphBuildReport(document_id=plan.document.document_id)
    enrich(plan, report, client)
    assert report.failures == {"e1": "Gemini transport error"}
    assert report.model_requests == 3 and not list(tmp_path.glob("*.json"))


def test_proposal_validation_and_no_unverified_promotion() -> None:
    plan = example()
    source = plan.chunks[0]
    with pytest.raises(ValidationError):
        Proposal.model_validate({"predicate": "UNSUPPORTED"})
    proposal = Proposal(
        subject="1000-1111",
        category="HeatSensor",
        description="test",
        predicate="HAS_SPECIFICATION",
        object="90°F (32°C)",
        property_name="Additional set point",
        condition="",
        quote=source.text,
    )
    assert review(plan, source, proposal) == "corroborated"
    proposal.property_name = "Unverified measurement"
    assert review(plan, source, proposal) == "needs_review"
    proposal.object = "200°F"
    assert review(plan, source, proposal) == "rejected"
    assert len(plan.facts) == 1


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_GEMINI_TESTS") != "1", reason="opt-in real Gemini calls"
)
def test_live_gemini(tmp_path: Path) -> None:
    client = GeminiClient(Settings(), tmp_path)
    try:
        text = "1000-1000 sensor provides an additional 80°F set point."
        result = client.extract([text])
        assert text in result and isinstance(result[text], list)
        assert client.extract([text]) == result and client.hits == 1
    finally:
        client.close()
