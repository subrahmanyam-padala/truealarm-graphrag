"""Run ingestion locally, independent of the API, database and model clients."""

from pathlib import Path

from .chunker import build_chunks
from .models import ExtractionWarning, IngestionManifest
from .pdf_parser import clean_pages, parse_pages
from .storage import persist
from .table_extractor import extract_tables
from .validator import validate_pdf


def ingest_pdf(
    path: Path,
    output_dir: Path,
    *,
    target_tokens: int = 450,
    overlap_tokens: int = 40,
) -> IngestionManifest:
    document, data = validate_pdf(path)
    warnings: list[ExtractionWarning] = []
    pages = parse_pages(data, warnings)
    tables = extract_tables(data, pages, warnings)
    clean_pages(pages)
    chunks = build_chunks(
        document,
        pages,
        tables,
        target_tokens=target_tokens,
        overlap_tokens=overlap_tokens,
    )
    return persist(output_dir, document, pages, tables, chunks, warnings)
