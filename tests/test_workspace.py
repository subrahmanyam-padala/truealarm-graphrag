"""Exercise browser endpoints with a synthetic source and no external services."""
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.ingestion.pipeline import ingest_pdf
from app.main import create_app
from tests.pdf_fixtures import sample_pdf


def test_document_and_pdf(tmp_path):
    path = sample_pdf(tmp_path / "source.pdf")
    source = ingest_pdf(path, tmp_path / "processed")
    settings = Settings(data_dir=tmp_path, pdf_path=path)
    with patch("app.runtime.Encoder", side_effect=RuntimeError), TestClient(create_app(settings)) as client:
        result = client.get("/document").json()
        assert result["document_id"] == source.document_id
        assert len(result["evidence"]) == source.statistics.table_row_chunks + source.statistics.narrative_chunks
        assert str(tmp_path) not in str(result)
        url = f"/document/{source.document_id}/pdf"
        response = client.get(url)
        assert response.content == path.read_bytes()
        assert response.headers["content-type"] == "application/pdf"
        assert "no-store" in response.headers["cache-control"]
        assert client.get("/document/other/pdf").status_code == 404
        assert client.get("/document/%2e%2e%2fsource.pdf/pdf").status_code == 404
        assert client.get(url, params={"path": "other.pdf"}).content == path.read_bytes()
        path.write_bytes(b"%PDF-modified")
        assert client.get(url).status_code == 409
        path.unlink()
        assert client.get(url).status_code == 404
        assert client.get("/document").status_code == 200
        (tmp_path / "processed" / source.document_id / "chunks.json").write_text("[]")
        assert client.get("/document").status_code == 503


def test_overview_unavailable(tmp_path):
    path = sample_pdf(tmp_path / "source.pdf")
    ingest_pdf(path, tmp_path / "processed")
    with (patch("app.runtime.Encoder", side_effect=RuntimeError),
          patch("app.workspace.ROOT", tmp_path),
          TestClient(create_app(Settings(data_dir=tmp_path, pdf_path=path))) as client):
        response = client.get("/overview")
        assert response.status_code == 200
        assert response.json()["nodes"] is None
        assert response.json()["benchmark"] == []
        folder = tmp_path / "evaluation/results/v2"
        folder.mkdir(parents=True)
        (folder / "comparison.json").write_text("invalid")
        assert client.get("/overview").json()["benchmark"] == []
