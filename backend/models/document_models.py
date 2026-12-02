
from dataclasses import dataclass, field
from enum import Enum


@dataclass
class BoundingBox:
    """Coordinates describing an element on a PDF page."""
    x0: float
    y0: float
    x1: float
    y1: float


class ContentType(str, Enum):
    """Generic content categories supported by the document pipeline."""
    TEXT = "text"
    HEADING = "heading"
    TABLE = "table"
    LIST = "list"
    IMAGE = "image"
    UNKNOWN = "unknown"


@dataclass
class TableCell:
    """A single cell in a structured table."""
    text: str
    row_index: int
    col_index: int
    bbox: BoundingBox | None = None


@dataclass
class TableBlock:
    """A table represented by headers and rows, without fixed column names."""
    page_number: int
    table_index: int
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    bbox: BoundingBox | None = None
    extraction_note: str = ""

    def to_text(self) -> str:
        """Convert the table to a search-friendly text representation."""
        lines = []

        if self.headers:
            lines.append(" | ".join(self.headers))

        for index, row in enumerate(self.rows, start=1):
            lines.append(f"Row {index}: " + " | ".join(row))

        return "\n".join(lines)


@dataclass
class ContentBlock:
    """A generic element extracted from a PDF page."""
    content_type: ContentType
    text: str
    page_number: int
    block_index: int
    bbox: BoundingBox | None = None
    table: TableBlock | None = None
    section_heading: str = ""


@dataclass
class DocumentPage:
    """Structured representation of one PDF page."""
    page_number: int
    width: float
    height: float
    blocks: list[ContentBlock] = field(default_factory=list)
    raw_text: str = ""
    extraction_warnings: list[str] = field(default_factory=list)


@dataclass
class DocumentRecord:
    """Root representation of an extracted PDF document."""
    document_id: str
    filename: str
    page_count: int
    pages: list[DocumentPage] = field(default_factory=list)
    extraction_warnings: list[str] = field(default_factory=list)


@dataclass
class Chunk:
    """Text prepared for embedding, with its source metadata."""
    text: str
    document_id: str
    page_number: int
    content_type: ContentType
    chunk_index: int
    page_numbers: list[int] = field(default_factory=list)
    section_heading: str = ""
    table_index: int | None = None
    source_block_index: int | None = None
    source_block_indices: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Preserve the primary page even when callers omit page_numbers.
        if not self.page_numbers:
            self.page_numbers = [self.page_number]
