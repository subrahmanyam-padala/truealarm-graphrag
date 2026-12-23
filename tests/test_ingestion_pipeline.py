import json
import os
from hashlib import sha256
from pathlib import Path

import pytest

from app.config import Settings
from app.ingestion.models import IngestionManifest
from app.ingestion.pipeline import ingest_pdf
from tests.pdf_fixtures import sample_pdf


def snapshot(directory: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def test_idempotent_publication(tmp_path: Path) -> None:
    source = sample_pdf(tmp_path / "fixture.pdf")
    output = tmp_path / "processed"
    result = ingest_pdf(source, output)
    folder = output / result.document_id
    before = snapshot(folder)
    assert set(before) == {
        "manifest.json",
        "metadata.json",
        "pages.json",
        "tables.json",
        "chunks.json",
        "full_text.txt",
        "extraction_report.json",
    }
    assert IngestionManifest.model_validate_json(before["manifest.json"]) == result
    for name, digest in result.artifact_sha256.items():
        assert sha256(before[name]).hexdigest() == digest
    assert len(before["full_text.txt"].decode().split("\f")) == 5
    assert ingest_pdf(source, output) == result
    assert snapshot(folder) == before
    assert list(output.iterdir()) == [folder]
    chunks = json.loads(before["chunks.json"])
    rows = [chunk for chunk in chunks if chunk["content_type"] == "table_row"]
    assert len(rows) == result.statistics.table_rows == 3
    assert rows[-1]["table_number"] == 6 and rows[-1]["row_index"] == 3
    assert rows[-1]["page_number"] == 5 and rows[-1]["bounding_boxes"]
    assert "Product B" in rows[-1]["text"] and "Product A" not in rows[-1]["text"]


@pytest.mark.parametrize("previous", [False, True])
def test_failed_write_never_publishes_partial_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    previous: bool,
) -> None:
    source = sample_pdf(tmp_path / "fixture.pdf")
    output = tmp_path / "processed"
    if previous:
        result = ingest_pdf(source, output)
        folder = output / result.document_id
        before = snapshot(folder)
    write = Path.write_bytes

    def interrupted(path: Path, data: bytes) -> int:
        if path.name == "chunks.json":
            raise OSError("simulated write failure")
        return write(path, data)

    monkeypatch.setattr(Path, "write_bytes", interrupted)
    with pytest.raises(OSError, match="simulated"):
        ingest_pdf(source, output)
    if previous:
        assert snapshot(folder) == before
        assert list(output.iterdir()) == [folder]
    else:
        assert not list(output.iterdir())


def test_rollback_after_directory_swap_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = sample_pdf(tmp_path / "fixture.pdf")
    output = tmp_path / "processed"
    folder = output / ingest_pdf(source, output).document_id
    before = snapshot(folder)
    rename = Path.rename

    def fail_publication(path: Path, target: Path) -> Path:
        if path.name.endswith(".partial"):
            raise OSError("simulated publish failure")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail_publication)
    with pytest.raises(OSError, match="simulated publish"):
        ingest_pdf(source, output)
    assert snapshot(folder) == before
    assert list(output.iterdir()) == [folder]


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_PDF_TESTS") != "1", reason="opt-in private PDF")
def test_datasheet(tmp_path: Path) -> None:
    source = Settings().pdf_path
    original = sha256(source.read_bytes()).hexdigest()
    result = ingest_pdf(source, tmp_path)
    folder = tmp_path / result.document_id
    files = snapshot(folder)
    assert result.statistics.pages == 6
    assert result.statistics.table_rows == result.statistics.table_row_chunks == 43
    assert json.loads(files["metadata.json"])["revision"] == "31"
    pages = json.loads(files["pages.json"])
    assert [p["page_number"] for p in pages] == list(range(1, 7))
    tables = json.loads(files["tables.json"])
    assert [t["table_number"] for t in tables] == list(range(1, 10))
    assert [len(t["rows"]) for t in tables] == [4, 2, 8, 5, 5, 12, 3, 1, 3]
    assert tables[5]["page_numbers"] == [4, 5]
    assert [r["page_number"] for r in tables[5]["rows"]] == [4] * 5 + [5] * 7
    assert not {"ambiguous_table", "unmatched_grid"} & {w.code for w in result.warnings}
    chunks = json.loads(files["chunks.json"])
    assert len({c["evidence_id"] for c in chunks}) == len(chunks)
    assert all(c["document_id"] == result.document_id for c in chunks)
    assert all(c["bounding_boxes"] and c["source_file"] == source.name for c in chunks)

    def evidence(page: int, table: int | None, *terms: str) -> list[dict]:
        return [
            c
            for c in chunks
            if c["page_number"] == page
            and c["table_number"] == table
            and all(term in c["text"] for term in terms)
        ]

    assert evidence(3, None, "4098-9734", "additional 190°F (88°C) set point")
    assert evidence(2, None, "transmit", "every four seconds")
    assert evidence(2, 1, "2098-9739")
    assert not evidence(2, None, "4098-9789", "4098-9791")
    assert any(w.code == "unconfirmed_example" for w in result.warnings)
    assert evidence(3, 2, "190°F", "4098-9734")
    assert not evidence(3, 2, "155°F", "4098-9734")
    assert evidence(4, 3, "4098-9791", "NOT compatible", "2098-9737")
    assert evidence(4, 3, "4098-9780", "4098-9860")
    (restricted,) = evidence(4, 4, "only compatible with IDNet")
    assert restricted["metadata"]["values"]["SKU"] == "4098-9734"
    assert "4100ES, 4010ES, and 4007ES" in restricted["text"]
    assert evidence(4, 5, "2098-9737", "4098-9791 base")
    assert evidence(4, 5, "4098-9860", "4098-9780 base")
    assert not evidence(4, 5, "4098-9860", "4098-9791 base")
    assert evidence(5, 6, "Humidity range", "10% to 95% RH")
    assert evidence(5, 6, "Operating temperature range", "4098-9734", "66°C")
    assert not evidence(5, 6, "4098-9714", "66°C")
    assert evidence(5, 7, "270 μA")
    assert evidence(4, 6, "mm²")
    assert not evidence(5, None, "270 μA")
    assert not evidence(4, None, "2098-9737")
    assert ingest_pdf(source, tmp_path) == result
    assert snapshot(folder) == files
    assert sha256(source.read_bytes()).hexdigest() == original == result.sha256
