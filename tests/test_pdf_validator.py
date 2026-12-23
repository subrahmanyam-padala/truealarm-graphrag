from hashlib import sha256
from pathlib import Path

import pytest

from app.ingestion.validator import PDFValidationError, validate_pdf
from tests.pdf_fixtures import sample_pdf


def test_metadata_and_content_identity(tmp_path: Path) -> None:
    source = sample_pdf(tmp_path / "example.PDF")
    original = source.read_bytes()
    metadata, data = validate_pdf(source)
    assert original == data == source.read_bytes()
    assert metadata.sha256 == sha256(original).hexdigest()
    assert metadata.filename == "example.PDF"
    assert metadata.title == "Test instrument"
    assert metadata.page_count == 5
    assert metadata.pdf_metadata["author"] == "Fixture"
    assert (metadata.revision, metadata.revision_date) == ("12", "03/2025")
    copy = tmp_path / "copy.pdf"
    copy.write_bytes(original)
    assert validate_pdf(copy)[0].document_id == metadata.document_id


@pytest.mark.parametrize(
    "filename, data",
    [
        ("wrong.txt", b"%PDF-1.4"),
        ("empty.pdf", b""),
        ("fake.pdf", b"data"),
        ("broken.pdf", b"%PDF-1.4\njunk\n%%EOF"),
    ],
)
def test_invalid_input(tmp_path: Path, filename: str, data: bytes) -> None:
    source = tmp_path / filename
    source.write_bytes(data)
    with pytest.raises(PDFValidationError):
        validate_pdf(source)


def test_missing_pdf(tmp_path: Path) -> None:
    with pytest.raises(PDFValidationError, match="not found"):
        validate_pdf(tmp_path / "absent.pdf")


def test_encrypted_pdf(tmp_path: Path) -> None:
    path = sample_pdf(tmp_path / "locked.pdf", password="fixture")
    with pytest.raises(PDFValidationError, match="Password-protected"):
        validate_pdf(path)
