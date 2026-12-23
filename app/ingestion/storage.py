"""Publish a verified set of UTF-8 artifacts with a completion marker."""

import json
from hashlib import sha256
from pathlib import Path
from shutil import rmtree
from uuid import uuid4

from pydantic import TypeAdapter

from .models import (
    DocumentMetadata,
    EvidenceChunk,
    ExtractedPage,
    ExtractedTable,
    ExtractionWarning,
    IngestionManifest,
    Statistics,
)


def _json(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode()


def _publish(stage: Path, target: Path) -> None:
    if not target.exists():
        stage.rename(target)
        return
    if target.is_symlink() or not (target / "manifest.json").is_file():
        raise FileExistsError(f"Refusing to replace an unmanaged directory: {target}")
    previous = IngestionManifest.model_validate_json(
        (target / "manifest.json").read_bytes()
    )
    if previous.document_id != target.name or any(
        not child.is_file() or child.is_symlink() or not (stage / child.name).is_file()
        for child in target.iterdir()
    ):
        raise FileExistsError(f"Unexpected content in {target}")

    backup = target.with_name(f".{target.name}.{uuid4().hex}.backup")
    target.rename(backup)
    try:
        stage.rename(target)
    except BaseException:
        backup.rename(target)
        raise
    rmtree(backup)


def persist(
    root: Path,
    document: DocumentMetadata,
    pages: list[ExtractedPage],
    tables: list[ExtractedTable],
    chunks: list[EvidenceChunk],
    warnings: list[ExtractionWarning],
) -> IngestionManifest:
    stats = Statistics(
        pages=len(pages),
        tables=len(tables),
        table_rows=sum(len(t.rows) for t in tables),
        narrative_chunks=sum(c.content_type == "narrative" for c in chunks),
        table_row_chunks=sum(c.content_type == "table_row" for c in chunks),
    )
    if [p.page_number for p in pages] != list(range(1, document.page_count + 1)):
        raise ValueError("Missing or unordered source pages")
    expected = {
        (r.page_number, t.table_number, r.row_index) for t in tables for r in t.rows
    }
    actual = {
        (c.page_number, c.table_number, c.row_index)
        for c in chunks
        if c.content_type == "table_row"
    }
    if (
        expected != actual
        or len(actual) != stats.table_rows
        or (stats.table_rows != stats.table_row_chunks)
    ):
        raise ValueError("Table evidence does not cover each row exactly once")
    if len({c.evidence_id for c in chunks}) != len(chunks) or any(
        c.document_id != document.document_id
        or c.source_file != document.filename
        or c.page_number > document.page_count
        for c in chunks
    ):
        raise ValueError("Duplicate or invalid evidence reference")

    report = {
        "statistics": stats.model_dump(),
        "warnings": [w.model_dump() for w in warnings],
        "pages": [
            {
                "page_number": p.page_number,
                "raw_characters": len(p.raw_text),
                "narrative_characters": len(p.cleaned_text),
                "images": len(p.image_boxes),
            }
            for p in pages
        ],
        "tables": [
            {
                "table_number": t.table_number,
                "page_numbers": t.page_numbers,
                "row_count": len(t.rows),
                "note_count": len(t.notes),
            }
            for t in tables
        ],
    }
    files = {
        "metadata.json": _json(document.model_dump()),
        "pages.json": _json([p.model_dump() for p in pages]),
        "tables.json": _json([t.model_dump() for t in tables]),
        "chunks.json": _json([c.model_dump() for c in chunks]),
        "full_text.txt": "\f".join(p.raw_text for p in pages).encode(),
        "extraction_report.json": _json(report),
    }
    manifest = IngestionManifest(
        document_id=document.document_id,
        sha256=document.sha256,
        statistics=stats,
        warnings=warnings,
        artifact_sha256={
            name: sha256(data).hexdigest() for name, data in files.items()
        },
    )
    root.mkdir(parents=True, exist_ok=True)
    stage = root / f".{document.document_id}.{uuid4().hex}.partial"
    stage.mkdir()
    try:
        for name, data in files.items():
            path = stage / name
            path.write_bytes(data)
            if path.read_bytes() != data:
                raise OSError(f"Artifact verification failed for {name}")
        # Revalidate after assembling continuations and adding scoped notes.
        for filename, schema in (
            ("metadata", DocumentMetadata),
            ("pages", list[ExtractedPage]),
            ("tables", list[ExtractedTable]),
            ("chunks", list[EvidenceChunk]),
        ):
            TypeAdapter(schema).validate_json((stage / f"{filename}.json").read_bytes())
        marker = stage / "manifest.json"
        marker.write_bytes(_json(manifest.model_dump()))
        if IngestionManifest.model_validate_json(marker.read_bytes()) != manifest:
            raise OSError("Manifest verification failed")
        _publish(stage, root / document.document_id)
    finally:
        if stage.exists():
            rmtree(stage)
    return manifest
