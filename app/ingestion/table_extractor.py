"""Resolve ruled, numbered tables from geometry, including row and column spans."""

import re
from io import BytesIO

import pdfplumber
from pdfplumber.table import Table

from .models import (
    BBox,
    ExtractedPage,
    ExtractedTable,
    ExtractionWarning,
    TableCell,
    TableNote,
    TablePart,
    TableRow,
    TextBlock,
)
from .pdf_parser import CAPTION

SKU = re.compile(r"\b\d{4}-\d{4}\b")
SUPERSCRIPTS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _flatten(text: str) -> str:
    return " ".join(text.split())


def _inside(block: TextBlock, box: BBox) -> bool:
    x0, y0, x1, y1 = block.bbox
    return box[0] <= (x0 + x1) / 2 <= box[2] and box[1] <= (y0 + y1) / 2 <= box[3]


def _values(grid: Table) -> dict[BBox, str]:
    """Keep line breaks and recover raised unit exponents from glyph geometry."""
    result = {}
    for row, strings in zip(grid.rows, grid.extract(), strict=True):
        for box, text in zip(row.cells, strings, strict=True):
            if box is None:
                continue
            if text and re.search(r"m[23]\b", text):
                chars = [
                    c
                    for c in grid.page.chars
                    if box[0] <= c["x0"] < box[2] and box[1] <= c["top"] < box[3]
                ]
                raised = [
                    digit["text"]
                    for unit, digit in zip(chars, chars[1:])
                    if unit["text"] == "m"
                    and digit["text"] in ("2", "3")
                    and digit["size"] < unit["size"]
                    and digit["top"] < unit["top"]
                    and abs(digit["x0"] - unit["x1"]) < 1
                ]
                if raised == re.findall(r"m([23])\b", text):
                    text = re.sub(
                        r"(?<=m)[23]\b", lambda m: m[0].translate(SUPERSCRIPTS), text
                    )
            result[box] = text or ""
    return result


def _part_rows(
    grid: Table,
    page: int,
    offset: int,
) -> tuple[list[str], list[TableRow], list[tuple[str, BBox]]]:
    values = _values(grid)
    header_boxes = [box for box in grid.rows[0].cells if box]
    headers = [_flatten(values[box]) for box in header_boxes]
    if not all(headers) or len(set(headers)) != len(headers):
        raise ValueError("Blank or duplicate column heading")

    rows, notes = [], []
    for index, physical in enumerate(grid.rows[1:], 1):
        # Some cell rectangles span several rows. Row.bbox can include their
        # entire height, so use the next physical row's top as the boundary.
        top = physical.bbox[1]
        bottom = (
            grid.rows[index + 1].bbox[1] if index + 1 < len(grid.rows) else grid.bbox[3]
        )
        strip = (grid.bbox[0], top, grid.bbox[2], bottom)
        active = sorted(box for box in values if box[1] <= top < box[3])
        if len(active) == 1 and values[active[0]].lower().startswith("note:"):
            notes.append((_flatten(values[active[0]]), active[0]))
            continue

        cells = []
        grouped: dict[str, list[str]] = {name: [] for name in headers}
        for box in active:
            matches = [
                name
                for name, header in zip(headers, header_boxes, strict=True)
                if header[0] - 0.5 <= box[0] and box[2] <= header[2] + 0.5
            ]
            if len(matches) != 1:
                raise ValueError("Body cell crosses unrelated column headings")
            name = matches[0]
            grouped[name].append(_flatten(values[box]))
            cells.append(
                TableCell(
                    header=name,
                    text=values[box],
                    bbox=box,
                    inherited=box[1] < top,
                )
            )
        if not all(grouped.values()):
            raise ValueError("A column has no covering cell")
        rows.append(
            TableRow(
                page_number=page,
                row_index=offset + len(rows) + 1,
                bbox=strip,
                cells=cells,
                values={key: " ".join(parts).strip() for key, parts in grouped.items()},
            )
        )
    if not rows:
        raise ValueError("No data rows")
    return headers, rows, notes


def _outside_notes(page: ExtractedPage, box: BBox) -> list[TextBlock]:
    """Only attach an immediately adjacent note or its bullet list."""
    below = sorted(
        (
            b
            for b in page.blocks
            if b.bbox[1] >= box[3] - 0.5 and box[0] - 3 <= b.bbox[0] < box[2]
        ),
        key=lambda b: b.bbox[1],
    )
    if not below or below[0].bbox[1] - box[3] > 12:
        return []
    first = below[0]
    if not first.text.lower().startswith("note:"):
        return []
    if first.text.lower() != "note:":
        return [first]
    notes = []
    last = first
    for block in below[1:]:
        if not block.text.startswith("•") or block.bbox[1] - last.bbox[3] > 10:
            break
        notes.append(block)
        last = block
    if notes:
        first.kind = "note"
    return notes


def _qualify(
    table: ExtractedTable,
    rows: list[TableRow],
    text: str,
    box: BBox,
    warnings: list[ExtractionWarning],
) -> None:
    # A note naming a product, temperature or suffix is not a table-wide rule.
    targets = SKU.findall(text)
    degrees = re.findall(r"\d+°F", text)
    suffix = re.search(r"ending in (\w+)", text, re.I)
    if degrees:
        targets = degrees
    elif suffix:
        targets = [suffix[1]]
    matched = [
        row
        for row in rows
        if not targets or any(t in row.values[table.headers[0]] for t in targets)
    ]
    if not matched:
        warnings.append(
            ExtractionWarning(
                code="unresolved_note",
                page_number=rows[0].page_number,
                table_number=table.table_number,
                message="Review note scope in tables.json.",
            )
        )
    for row in matched:
        row.notes.append(text)
    table.notes.append(
        TableNote(
            page_number=rows[0].page_number,
            text=text,
            bbox=box,
            row_indices=[row.row_index for row in matched],
        )
    )


def extract_tables(
    data: bytes,
    pages: list[ExtractedPage],
    warnings: list[ExtractionWarning],
) -> list[ExtractedTable]:
    tables: dict[int, ExtractedTable] = {}
    raw = "\n".join(page.raw_text for page in pages)
    section = None
    with pdfplumber.open(BytesIO(data)) as pdf:
        for page, source in zip(pages, pdf.pages, strict=True):
            grids = source.find_tables()
            for caption in page.blocks:
                if caption.kind == "heading":
                    section = caption.text
                if caption.kind != "caption":
                    continue
                match = CAPTION.match(caption.text)
                if match is None:
                    raise ValueError("Invalid numbered table caption")
                number, title = int(match[1]), match[2]
                candidates = [
                    grid
                    for grid in grids
                    if -3 <= grid.bbox[1] - caption.bbox[3] <= 30
                    and grid.bbox[0] - 3 <= caption.bbox[0] <= grid.bbox[2]
                ]
                title = re.sub(r"\s*\(continued\)$", "", title, flags=re.I)
                existing = tables.get(number)
                try:
                    if len(candidates) != 1:
                        raise ValueError("No unique ruled grid below caption")
                    grid = candidates[0]
                    headers, rows, notes = _part_rows(
                        grid,
                        page.page_number,
                        len(existing.rows) if existing else 0,
                    )
                    if existing and (
                        existing.headers != headers
                        or existing.title != title
                        or existing.page_numbers[-1] + 1 != page.page_number
                    ):
                        raise ValueError(
                            "Mismatched continuation title, headers or page"
                        )
                except ValueError as exc:
                    warnings.append(
                        ExtractionWarning(
                            code="ambiguous_table",
                            page_number=page.page_number,
                            table_number=number,
                            message=f"{exc}. Retained in page text.",
                        )
                    )
                    caption.kind = "paragraph"
                    continue

                part = TablePart(
                    page_number=page.page_number,
                    bbox=grid.bbox,
                    caption_bbox=caption.bbox,
                    header_boxes=[c for c in grid.rows[0].cells if c],
                )
                if existing:
                    existing.parts.append(part)
                    existing.page_numbers.append(page.page_number)
                    existing.rows.extend(rows)
                    table = existing
                else:
                    table = ExtractedTable(
                        table_number=number,
                        title=title,
                        section=section,
                        headers=headers,
                        page_numbers=[page.page_number],
                        parts=[part],
                        rows=rows,
                    )
                    tables[number] = table
                grids.remove(grid)
                for block in page.blocks:
                    if _inside(block, grid.bbox):
                        block.kind = "table"
                for block in _outside_notes(page, grid.bbox):
                    block.kind = "note"
                    notes.append((block.text, block.bbox))
                for text, box in notes:
                    _qualify(table, rows, text, box, warnings)

                examples = {
                    sku
                    for row in rows
                    for cell in row.cells
                    if "Example" in cell.text
                    for sku in SKU.findall(cell.text)
                }
                for sku in sorted(examples):
                    if raw.count(sku) == 1:
                        warnings.append(
                            ExtractionWarning(
                                code="unconfirmed_example",
                                page_number=page.page_number,
                                table_number=number,
                                message=f"Example SKU {sku} occurs only once. "
                                "Check against other selections. Kept as printed.",
                            )
                        )
            if grids:
                warnings.append(
                    ExtractionWarning(
                        code="unmatched_grid",
                        page_number=page.page_number,
                        message="Unmatched ruled grid retained as page text.",
                    )
                )
    return list(tables.values())
