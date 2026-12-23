"""Create citable, page-local evidence without model or network access."""

import re
from collections.abc import Iterator
from hashlib import sha256

from .models import (
    DocumentMetadata,
    EvidenceChunk,
    ExtractedPage,
    ExtractedTable,
    TextBlock,
)
from .pdf_parser import NARRATIVE


def _identifier(document: str, location: str, text: str) -> str:
    return "ev_" + sha256(f"{document}\0{location}\0{text}".encode()).hexdigest()


def _sections(page: ExtractedPage) -> Iterator[tuple[str | None, list[TextBlock]]]:
    current: list[TextBlock] = []
    section = None
    for block in page.blocks:
        if block.kind not in NARRATIVE:
            continue
        if (
            block.kind == "heading"
            or (
                block.kind == "subheading"
                and (re.match(r"\d{4}-\d{4}", block.text) or block.text.endswith(":"))
            )
            or block.text.startswith("* ")
        ):
            if current:
                yield section, current
            section = None if block.text.startswith("* ") else block.text
            current = []
        current.append(block)
    if current:
        yield section, current


def _windows(
    blocks: list[TextBlock],
    limit: int,
    overlap: int,
) -> Iterator[list[TextBlock]]:
    """Use whole paragraphs, splitting long ones only at sentence boundaries."""
    window: list[TextBlock] = []
    length = 0
    for block in blocks:
        parts = [block.text]
        if len(block.text) > limit:
            parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", block.text)
        for part in parts:
            if window and length + len(part) + 2 > limit:
                tail: list[TextBlock] = []
                if len(window) > 1 and window[-1].kind == "subheading":
                    tail.append(window.pop())
                yield window
                length = sum(len(b.text) + 2 for b in tail)
                for prior in reversed(window) if not tail else ():
                    size = len(prior.text) + 2
                    if length + size > min(overlap, limit - len(part) - 2):
                        break
                    tail.insert(0, prior)
                    length += size
                window = tail
            window.append(block.model_copy(update={"text": part}))
            length += len(part) + 2
    if window:
        yield window


def build_chunks(
    document: DocumentMetadata,
    pages: list[ExtractedPage],
    tables: list[ExtractedTable],
    *,
    target_tokens: int = 450,
    overlap_tokens: int = 40,
) -> list[EvidenceChunk]:
    if not 0 <= overlap_tokens < target_tokens:
        raise ValueError("Require 0 <= overlap_tokens < target_tokens")
    chunks = []
    doc_id = document.document_id
    for page in pages:
        number = page.page_number
        ordinal = 0
        for section, blocks in _sections(page):
            # A standalone section title still supplies context for table rows.
            if len(blocks) == 1 and blocks[0].kind == "heading":
                continue
            for window in _windows(blocks, target_tokens * 4, overlap_tokens * 4):
                ordinal += 1
                text = "\n\n".join(b.text for b in window)
                chunks.append(
                    EvidenceChunk(
                        evidence_id=_identifier(doc_id, f"{number}/n/{ordinal}", text),
                        document_id=doc_id,
                        source_file=document.filename,
                        page_number=number,
                        section=section,
                        content_type="narrative",
                        text=text,
                        bounding_boxes=list(dict.fromkeys(b.bbox for b in window)),
                        metadata={"page_chunk_index": ordinal},
                    )
                )

        for table in tables:
            if number not in table.page_numbers:
                continue
            part = next(p for p in table.parts if p.page_number == number)
            for row in table.rows:
                if row.page_number != number:
                    continue
                location = f"{number}/t/{table.table_number}/{row.row_index}"
                text = "\n".join(
                    [
                        f"Table {table.table_number}: {table.title}",
                        *(f"{key}: {row.values[key]}" for key in table.headers),
                        *row.notes,
                    ]
                )
                boxes = [
                    part.caption_bbox,
                    *part.header_boxes,
                    *(c.bbox for c in row.cells),
                    *(
                        note.bbox
                        for note in table.notes
                        if row.row_index in note.row_indices
                    ),
                ]
                chunks.append(
                    EvidenceChunk(
                        evidence_id=_identifier(doc_id, location, text),
                        document_id=doc_id,
                        source_file=document.filename,
                        page_number=number,
                        section=table.section,
                        table_number=table.table_number,
                        row_index=row.row_index,
                        content_type="table_row",
                        text=text,
                        bounding_boxes=boxes,
                        metadata={
                            "title": table.title,
                            "headers": table.headers,
                            "values": row.values,
                            "notes": row.notes,
                            "row_bbox": list(row.bbox),
                            "inherited_headers": [
                                c.header for c in row.cells if c.inherited
                            ],
                        },
                    )
                )
    return chunks
