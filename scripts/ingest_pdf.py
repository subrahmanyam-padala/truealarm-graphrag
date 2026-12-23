"""Ingest a local datasheet and print measured results."""

import argparse
import sys
from pathlib import Path
from time import perf_counter

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.ingestion.pipeline import ingest_pdf


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", "--pdf-path", type=Path, help="Override PDF_PATH")
    parser.add_argument("--output-dir", type=Path, help="Parent of document folders")
    parser.add_argument("--target-tokens", type=int, default=450)
    parser.add_argument("--overlap-tokens", type=int, default=40)
    args = parser.parse_args()
    start = perf_counter()
    try:
        settings = get_settings()
        output = args.output_dir or settings.data_dir / "processed"
        result = ingest_pdf(
            args.pdf or settings.pdf_path,
            output,
            target_tokens=args.target_tokens,
            overlap_tokens=args.overlap_tokens,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Ingestion failed: {exc}", file=sys.stderr)
        return 1

    print(f"Document ID: {result.document_id}")
    for key, count in result.statistics.model_dump().items():
        print(f"{key.replace('_', ' ').capitalize()}: {count}")
    print(f"Warnings: {len(result.warnings)}")
    for warning in result.warnings:
        table = f", Table {warning.table_number}" if warning.table_number else ""
        print(f"  p. {warning.page_number}{table} [{warning.code}] {warning.message}")
    print(f"Output: {(output / result.document_id).resolve()}")
    print(f"Execution time: {perf_counter() - start:.3f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
