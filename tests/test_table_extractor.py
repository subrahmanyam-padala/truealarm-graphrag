from pathlib import Path

import pymupdf

from app.ingestion.pdf_parser import clean_pages, parse_pages
from app.ingestion.table_extractor import extract_tables
from tests.pdf_fixtures import sample_pdf


def test_continuation_with_spans_and_qualifiers(tmp_path: Path) -> None:
    data = sample_pdf(tmp_path / "grid.pdf").read_bytes()
    warnings = []
    pages = parse_pages(data, warnings)
    (table,) = extract_tables(data, pages, warnings)
    clean_pages(pages)
    assert table.table_number == 6
    assert table.page_numbers == [4, 5]
    assert table.headers == ["Specification", "Rating"]
    assert [row.row_index for row in table.rows] == [1, 2, 3]
    assert [row.page_number for row in table.rows] == [4, 5, 5]
    first, second, third = table.rows
    assert first.values["Rating"] == "12 V"
    assert second.values == {"Specification": "Temperature Product A", "Rating": "40°C"}
    assert third.values == {"Specification": "Temperature Product B", "Rating": "65°C"}
    assert third.cells[0].inherited
    assert third.cells[0].bbox == second.cells[0].bbox
    assert "Product B" in pages[4].raw_text
    assert "Product B" not in pages[4].cleaned_text


def test_missing_grid_is_flagged_and_text_retained() -> None:
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((40, 100), "Table 2: Unruled measurements")
        page.insert_text((40, 140), "Setting 12 V")
        data = doc.tobytes()
    warnings = []
    pages = parse_pages(data, warnings)
    assert not extract_tables(data, pages, warnings)
    clean_pages(pages)
    assert any(w.code == "ambiguous_table" and w.table_number == 2 for w in warnings)
    assert "Table 2" in pages[0].cleaned_text and "12 V" in pages[0].cleaned_text
