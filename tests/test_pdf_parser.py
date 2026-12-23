from pathlib import Path

from app.ingestion.pdf_parser import clean_pages, parse_pages
from tests.pdf_fixtures import sample_pdf


def test_order_margins_raw_and_sparse_pages(tmp_path: Path) -> None:
    data = sample_pdf(tmp_path / "layout.pdf").read_bytes()
    warnings = []
    pages = parse_pages(data, warnings)
    clean_pages(pages)
    assert [p.page_number for p in pages] == [1, 2, 3, 4, 5]
    first = pages[0]
    assert "Repeated running title" in first.raw_text
    assert "Repeated running title" not in first.cleaned_text
    assert "Rev. 12" not in first.cleaned_text
    assert "20°C" in first.cleaned_text
    assert first.cleaned_text.index("Left column second") < first.cleaned_text.index(
        "Right column first"
    )
    assert all(b.bbox[0] < b.bbox[2] for b in first.blocks)
    assert any(w.code == "sparse_text" and w.page_number == 2 for w in warnings)
