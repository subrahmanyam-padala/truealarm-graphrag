"""Read one immutable snapshot for hashing and both PDF engines."""

import re
from hashlib import sha256
from pathlib import Path

import pymupdf

from .models import DocumentMetadata


class PDFValidationError(ValueError):
    """The input is not a readable, unprotected PDF."""


def validate_pdf(path: Path) -> tuple[DocumentMetadata, bytes]:
    if path.suffix.lower() != ".pdf":
        raise PDFValidationError("Expected a .pdf file")
    if not path.is_file():
        raise PDFValidationError(f"PDF not found: {path}")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise PDFValidationError("Cannot read the PDF") from exc
    if not data:
        raise PDFValidationError("Empty PDF file")
    if not data.startswith(b"%PDF-"):
        raise PDFValidationError("Invalid PDF signature")

    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise PDFValidationError("Password-protected PDF")
            if not doc.page_count or doc.is_repaired or not doc.is_pdf:
                raise PDFValidationError("Damaged or empty PDF")
            metadata = doc.metadata
            count = doc.page_count
            revision = None
            for page in doc:
                rect = page.rect
                footer = page.get_text(
                    clip=(0, rect.height * 0.9, rect.width, rect.height)
                )
                if not revision:
                    revision = re.search(
                        r"\bRev(?:ision)?\.?\s*([\w.-]+)(?:\s+(\d{2}/\d{4}))?",
                        footer,
                        re.I,
                    )
    except PDFValidationError:
        raise
    except (RuntimeError, ValueError, IndexError, OSError) as exc:
        raise PDFValidationError("Corrupt or unreadable PDF") from exc

    digest = sha256(data).hexdigest()
    return (
        DocumentMetadata(
            document_id=f"doc_{digest}",
            sha256=digest,
            filename=path.name,
            page_count=count,
            title=metadata.get("title") or None,
            revision=revision[1] if revision else None,
            revision_date=revision[2] if revision else None,
            pdf_metadata=metadata,
        ),
        data,
    )
