from pathlib import Path

import pytest

from app.ingestion.chunker import build_chunks
from app.ingestion.models import TextBlock
from app.ingestion.pdf_parser import parse_pages
from app.ingestion.validator import validate_pdf
from tests.pdf_fixtures import sample_pdf


def test_chunk_boundaries_overlap_and_ids(tmp_path: Path) -> None:
    meta, data = validate_pdf(sample_pdf(tmp_path / "source.pdf"))
    pages = parse_pages(data, [])
    labels = [
        ("heading", "Alpha"),
        ("paragraph", "First measurement is 15°C."),
        ("paragraph", "Hold 35°C."),
        ("paragraph", "Last measurement is 12°C."),
        ("heading", "Beta"),
        ("paragraph", "Unrelated reading."),
    ]
    pages[0].blocks = [
        TextBlock(kind=kind, text=text, bbox=(10, i * 10, 190, i * 10 + 8))
        for i, (kind, text) in enumerate(labels)
    ]
    chunks = build_chunks(meta, pages[:1], [], target_tokens=14, overlap_tokens=4)
    assert len(chunks) == 3
    first, second, third = chunks
    assert "Hold 35°C." in first.text and "Hold 35°C." in second.text
    assert "Beta" not in second.text
    assert third.section == "Beta" and "°C" not in third.text
    assert all(c.page_number == 1 and c.source_file == "source.pdf" for c in chunks)
    assert all(c.table_number is None and c.bounding_boxes for c in chunks)
    assert len({c.evidence_id for c in chunks}) == len(chunks)
    assert chunks == build_chunks(
        meta, pages[:1], [], target_tokens=14, overlap_tokens=4
    )
    with pytest.raises(ValueError):
        build_chunks(meta, pages, [], target_tokens=20, overlap_tokens=20)
