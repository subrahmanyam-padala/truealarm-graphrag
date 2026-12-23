"""Validated records shared by extraction, evidence generation and persistence."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, JsonValue, PositiveInt, model_validator

BBox = tuple[float, float, float, float]
Text = Annotated[str, Field(min_length=1)]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class DocumentMetadata(BaseModel):
    document_id: Text
    sha256: Digest
    filename: Text
    page_count: PositiveInt
    title: str | None
    revision: str | None
    revision_date: str | None
    pdf_metadata: dict[str, str | None]


class ExtractionWarning(BaseModel):
    code: Text
    message: Text
    page_number: PositiveInt | None = None
    table_number: PositiveInt | None = None


class TextBlock(BaseModel):
    text: Text
    bbox: BBox
    kind: Literal[
        "heading",
        "subheading",
        "paragraph",
        "margin",
        "caption",
        "table",
        "note",
        "legal",
    ]


class ExtractedPage(BaseModel):
    page_number: PositiveInt
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    raw_text: str
    cleaned_text: str = ""
    blocks: list[TextBlock]
    image_boxes: list[BBox]


class TableCell(BaseModel):
    header: Text
    text: str
    bbox: BBox
    inherited: bool


class TableRow(BaseModel):
    page_number: PositiveInt
    row_index: PositiveInt
    bbox: BBox
    cells: list[TableCell] = Field(min_length=1)
    values: dict[str, str]
    notes: list[str] = Field(default_factory=list)


class TablePart(BaseModel):
    page_number: PositiveInt
    bbox: BBox
    caption_bbox: BBox
    header_boxes: list[BBox]


class TableNote(BaseModel):
    page_number: PositiveInt
    bbox: BBox
    text: Text
    row_indices: list[PositiveInt]


class ExtractedTable(BaseModel):
    table_number: PositiveInt
    title: Text
    section: str | None
    headers: list[Text] = Field(min_length=1)
    page_numbers: list[PositiveInt]
    parts: list[TablePart] = Field(min_length=1)
    rows: list[TableRow]
    notes: list[TableNote] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_sources(self) -> Self:
        if self.page_numbers != [part.page_number for part in self.parts]:
            raise ValueError("Inconsistent table page references")
        for index, row in enumerate(self.rows, 1):
            if row.row_index != index or row.page_number not in self.page_numbers:
                raise ValueError("Invalid row reference")
            if set(row.values) != set(self.headers):
                raise ValueError("Row does not match table headers")
        return self


class EvidenceChunk(BaseModel):
    evidence_id: Text
    document_id: Text
    source_file: Text
    page_number: PositiveInt
    section: str | None
    table_number: PositiveInt | None = None
    row_index: PositiveInt | None = None
    content_type: Literal["narrative", "table_row"]
    text: Text
    metadata: dict[str, JsonValue]
    bounding_boxes: list[BBox] = Field(min_length=1)

    @model_validator(mode="after")
    def check_reference(self) -> Self:
        is_row = self.content_type == "table_row"
        if is_row != (self.table_number is not None) or is_row != (
            self.row_index is not None
        ):
            raise ValueError("Only table evidence requires a table and row number")
        return self


class Statistics(BaseModel):
    pages: PositiveInt
    tables: int = Field(ge=0)
    table_rows: int = Field(ge=0)
    narrative_chunks: int = Field(ge=0)
    table_row_chunks: int = Field(ge=0)


class IngestionManifest(BaseModel):
    schema_version: Literal[1] = 1
    status: Literal["complete"] = "complete"
    document_id: Text
    sha256: Digest
    statistics: Statistics
    warnings: list[ExtractionWarning]
    artifact_sha256: dict[str, Digest]
