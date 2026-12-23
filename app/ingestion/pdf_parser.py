"""Extract text with physical page coordinates and a separate reading order."""

import re
from collections import Counter
from statistics import median

import pymupdf

from .models import BBox, ExtractedPage, ExtractionWarning, TextBlock

CAPTION = re.compile(r"^Table\s+(\d+)\s*[:.–-]\s*(.+)$", re.I)
FOOTER = re.compile(r"^(?:Page\s+\d+\b|[\w-]+\s+Rev\.\s*\d+)", re.I)
NARRATIVE = {"heading", "subheading", "paragraph"}


def enclosing(boxes: list[BBox]) -> BBox:
    left, top, right, bottom = zip(*boxes)
    return min(left), min(top), max(right), max(bottom)


def _blocks(page: pymupdf.Page) -> list[TextBlock]:
    source = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
    sizes = [s["size"] for b in source for line in b["lines"] for s in line["spans"]]
    normal = median(sizes) if sizes else 0
    result: list[TextBlock] = []
    for block in source:
        previous_y = None
        for line in block["lines"]:
            spans = line["spans"]
            text = " ".join("".join(s["text"] for s in spans).split())
            if not text:
                continue
            box = line["bbox"]
            size = spans[0]["size"]
            kind = "paragraph"
            if CAPTION.match(text):
                kind = "caption"
            elif text.startswith("©"):
                kind = "legal"
            elif size > normal * 1.12 and not text.startswith("Figure "):
                kind = "heading"
            elif (
                spans[0]["flags"] & 16
                and text != "Note:"
                and (all(s["flags"] & 16 for s in spans) or text.endswith(":"))
            ):
                kind = "subheading"

            # Keep separate bullets and product headings even in a single PDF block.
            if (
                previous_y is not None
                and result[-1].kind in ("paragraph", "legal")
                and kind == "paragraph"
                and (
                    size * 0.7 < box[1] - previous_y < size * 1.45
                    and abs(box[0] - result[-1].bbox[0]) < size * 4
                    or (result[-1].text in ("-", "•") and box[1] == previous_y)
                )
                and not text.startswith(("•", "- ", "Note:", "WARNING:"))
                and result[-1].text != "Note:"
            ):
                last = result[-1]
                separator = "" if last.text.endswith("-") and last.text != "-" else " "
                last.text += separator + text
                last.bbox = enclosing([last.bbox, box])
            else:
                result.append(TextBlock(text=text, bbox=box, kind=kind))
            previous_y = box[1]
    return result


def _reading_order(blocks: list[TextBlock], width: float) -> list[TextBlock]:
    """Read left then right within bands delimited by full-width material."""
    middle = width / 2
    left, right, ordered = [], [], []
    for block in sorted(blocks, key=lambda b: (b.bbox[1], b.bbox[0])):
        x0, _, x1, _ = block.bbox
        if x0 < middle - 8 and x1 > middle + 8:
            ordered.extend(left + right + [block])
            left, right = [], []
        elif x0 >= middle - 3:
            right.append(block)
        else:
            left.append(block)
    return ordered + left + right


def parse_pages(data: bytes, warnings: list[ExtractionWarning]) -> list[ExtractedPage]:
    pages = []
    margins: Counter[str] = Counter()
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            blocks = _blocks(page)
            height = page.rect.height
            margins.update(
                {
                    b.text
                    for b in blocks
                    if b.bbox[1] < height * 0.08 or b.bbox[1] > height * 0.93
                }
            )
            pages.append(
                ExtractedPage(
                    page_number=page.number + 1,
                    width=page.rect.width,
                    height=height,
                    raw_text=page.get_text(),
                    blocks=_reading_order(blocks, page.rect.width),
                    image_boxes=[img["bbox"] for img in page.get_image_info()],
                )
            )

    for page in pages:
        for block in page.blocks:
            y = block.bbox[1] / page.height
            if (y > 0.93 and FOOTER.match(block.text)) or (
                (y < 0.08 or y > 0.93)
                and margins[block.text] >= 2
                and block.kind != "caption"
            ):
                block.kind = "margin"
        if page.image_boxes:
            warnings.append(
                ExtractionWarning(
                    code="image_content",
                    page_number=page.page_number,
                    message="Image regions retained by location. Embedded labels need visual review.",
                )
            )
        available = " ".join(
            b.text for b in page.blocks if b.kind not in {"margin", "legal"}
        )
        if len(available.strip()) < 60:
            warnings.append(
                ExtractionWarning(
                    code="sparse_text",
                    page_number=page.page_number,
                    message="Little extractable body text. Check the original page.",
                )
            )
    return pages


def clean_pages(pages: list[ExtractedPage]) -> None:
    """Run after table matching so an unmatched caption stays visible."""
    for page in pages:
        page.cleaned_text = "\n\n".join(
            block.text for block in page.blocks if block.kind in NARRATIVE
        )
