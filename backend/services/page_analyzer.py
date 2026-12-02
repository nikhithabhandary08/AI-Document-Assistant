from dataclasses import dataclass, field

import pymupdf


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class PageBlock:
    """A positioned block of content extracted from a PDF page."""

    block_type: str
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    page_number: int
    metadata: dict = field(default_factory=dict)

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def center_x(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class LayoutSignal:
    """A detected layout characteristic with supporting evidence."""

    name: str
    confidence: float
    evidence: list[str] = field(default_factory=list)


@dataclass
class PageAnalysis:
    """Structured analysis of one PDF page."""

    page_number: int
    width: float
    height: float
    content_types: list[str]
    blocks: list[PageBlock]
    image_count: int
    text_length: int
    layout_signals: list[LayoutSignal] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# General helpers
# ---------------------------------------------------------------------------

def _clean_text(text: str) -> str:
    """Normalize whitespace in extracted PDF text."""

    return " ".join(text.split()).strip()


def _clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    """Keep a confidence value between 0 and 1."""

    return max(minimum, min(value, maximum))


def _group_positions(
    positions: list[float],
    tolerance: float,
) -> list[list[float]]:
    """Group nearby coordinates into spatial clusters."""

    if not positions:
        return []

    sorted_positions = sorted(positions)
    groups: list[list[float]] = []

    for position in sorted_positions:

        if not groups:
            groups.append([position])
            continue

        average = sum(groups[-1]) / len(groups[-1])

        if abs(position - average) <= tolerance:
            groups[-1].append(position)
        else:
            groups.append([position])

    return groups


def _is_heading_like(text: str) -> bool:
    """Detect simple heading-like text."""

    text = text.strip()

    if not text:
        return False

    if len(text) > 120:
        return False

    heading_words = (
        "abstract",
        "introduction",
        "background",
        "methodology",
        "methods",
        "results",
        "discussion",
        "conclusion",
        "references",
        "summary",
        "experience",
        "education",
        "skills",
        "projects",
    )

    lowered = text.lower()

    if lowered in heading_words:
        return True

    if text.endswith(":") and len(text) < 80:
        return True

    return False


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------

def _extract_text_blocks(
    page: pymupdf.Page,
    page_number: int,
) -> list[PageBlock]:
    """Extract positioned text blocks from a PDF page."""

    blocks: list[PageBlock] = []

    for raw_block in page.get_text("blocks"):

        if len(raw_block) < 5:
            continue

        x0, y0, x1, y1, text = raw_block[:5]

        cleaned = _clean_text(text)

        if not cleaned:
            continue

        block_type = (
            "heading"
            if _is_heading_like(cleaned)
            else "text"
        )

        blocks.append(
            PageBlock(
                block_type=block_type,
                text=cleaned,
                x0=float(x0),
                y0=float(y0),
                x1=float(x1),
                y1=float(y1),
                page_number=page_number,
            )
        )

    return blocks


# ---------------------------------------------------------------------------
# Image detection
# ---------------------------------------------------------------------------

def _extract_image_blocks(
    page: pymupdf.Page,
    page_number: int,
) -> list[PageBlock]:
    """Detect image regions on a PDF page."""

    image_blocks: list[PageBlock] = []

    images = page.get_images(full=True)

    for image_index, image in enumerate(images):

        xref = image[0]

        try:
            rectangles = page.get_image_rects(xref)

            if rectangles:

                for rectangle in rectangles:

                    image_blocks.append(
                        PageBlock(
                            block_type="image",
                            text="",
                            x0=float(rectangle.x0),
                            y0=float(rectangle.y0),
                            x1=float(rectangle.x1),
                            y1=float(rectangle.y1),
                            page_number=page_number,
                            metadata={
                                "image_index": image_index,
                                "xref": xref,
                            },
                        )
                    )

            else:

                image_blocks.append(
                    PageBlock(
                        block_type="image",
                        text="",
                        x0=0.0,
                        y0=0.0,
                        x1=0.0,
                        y1=0.0,
                        page_number=page_number,
                        metadata={
                            "image_index": image_index,
                            "xref": xref,
                        },
                    )
                )

        except Exception:

            image_blocks.append(
                PageBlock(
                    block_type="image",
                    text="",
                    x0=0.0,
                    y0=0.0,
                    x1=0.0,
                    y1=0.0,
                    page_number=page_number,
                    metadata={
                        "image_index": image_index,
                        "xref": xref,
                    },
                )
            )

    return image_blocks


# ---------------------------------------------------------------------------
# List detection
# ---------------------------------------------------------------------------

def _list_signal(
    text_blocks: list[PageBlock],
) -> LayoutSignal:
    """Calculate confidence that the page contains a list."""

    if not text_blocks:
        return LayoutSignal(
            name="list_like",
            confidence=0.0,
        )

    list_count = 0

    for block in text_blocks:

        text = block.text.strip()

        if (
            text.startswith("•")
            or text.startswith("- ")
            or text.startswith("* ")
        ):
            list_count += 1
            continue

        parts = text.split(maxsplit=1)

        if parts:

            first = parts[0].rstrip(".)")

            if first.isdigit():
                list_count += 1

    ratio = list_count / len(text_blocks)

    confidence = _clamp(
        ratio * 2.5
    )

    evidence = []

    if list_count:
        evidence.append(
            f"{list_count} list-like blocks detected"
        )

    if ratio >= 0.2:
        evidence.append(
            "list markers appear repeatedly"
        )

    return LayoutSignal(
        name="list_like",
        confidence=confidence,
        evidence=evidence,
    )


# ---------------------------------------------------------------------------
# Multi-column detection
# ---------------------------------------------------------------------------

def _multi_column_signal(
    text_blocks: list[PageBlock],
    page_width: float,
) -> LayoutSignal:
    """Calculate confidence that text is arranged in multiple columns."""

    if len(text_blocks) < 4:

        return LayoutSignal(
            name="multi_column",
            confidence=0.0,
        )

    groups = _group_positions(
        [block.x0 for block in text_blocks],
        tolerance=18.0,
    )

    meaningful_groups = [
        group
        for group in groups
        if len(group) >= 2
    ]

    if len(meaningful_groups) < 2:

        return LayoutSignal(
            name="multi_column",
            confidence=0.0,
        )

    centers = [
        sum(group) / len(group)
        for group in meaningful_groups
    ]

    centers.sort()

    largest_gap = 0.0

    for left, right in zip(
        centers,
        centers[1:],
    ):
        largest_gap = max(
            largest_gap,
            right - left,
        )

    normalized_gap = largest_gap / max(
        page_width,
        1.0,
    )

    confidence = _clamp(
        normalized_gap * 2.5
    )

    evidence = [
        f"{len(meaningful_groups)} repeated horizontal block groups"
    ]

    if normalized_gap >= 0.20:
        evidence.append(
            "large horizontal separation between text groups"
        )

    return LayoutSignal(
        name="multi_column",
        confidence=confidence,
        evidence=evidence,
    )


# ---------------------------------------------------------------------------
# Table-layout detection
# ---------------------------------------------------------------------------

def _table_signal(
    text_blocks: list[PageBlock],
) -> LayoutSignal:
    """
    Calculate confidence that the page contains a table-like layout.

    This is a structural signal, not a final table classifier.
    """

    if len(text_blocks) < 6:

        return LayoutSignal(
            name="table_like",
            confidence=0.0,
        )

    x_groups = _group_positions(
        [block.x0 for block in text_blocks],
        tolerance=12.0,
    )

    y_groups = _group_positions(
        [block.y0 for block in text_blocks],
        tolerance=10.0,
    )

    repeated_x_groups = [
        group
        for group in x_groups
        if len(group) >= 3
    ]

    repeated_y_groups = [
        group
        for group in y_groups
        if len(group) >= 3
    ]

    x_score = min(
        len(repeated_x_groups) / 3.0,
        1.0,
    )

    y_score = min(
        len(repeated_y_groups) / 4.0,
        1.0,
    )

    # Tables generally have repeated alignment in both dimensions.
    confidence = _clamp(
        (x_score * 0.55)
        + (y_score * 0.45)
    )

    evidence = []

    if repeated_x_groups:
        evidence.append(
            f"{len(repeated_x_groups)} repeated vertical alignment groups"
        )

    if repeated_y_groups:
        evidence.append(
            f"{len(repeated_y_groups)} repeated horizontal alignment groups"
        )

    if (
        len(repeated_x_groups) >= 2
        and len(repeated_y_groups) >= 3
    ):
        evidence.append(
            "repeated two-dimensional alignment suggests tabular structure"
        )

    return LayoutSignal(
        name="table_like",
        confidence=confidence,
        evidence=evidence,
    )


# ---------------------------------------------------------------------------
# Text signal
# ---------------------------------------------------------------------------

def _text_signal(
    text_blocks: list[PageBlock],
    text_length: int,
) -> LayoutSignal:
    """Calculate confidence that the page contains meaningful text."""

    if not text_blocks or text_length == 0:

        return LayoutSignal(
            name="text",
            confidence=0.0,
        )

    confidence = _clamp(
        min(
            1.0,
            0.4 + (len(text_blocks) / 20.0),
        )
    )

    return LayoutSignal(
        name="text",
        confidence=confidence,
        evidence=[
            f"{len(text_blocks)} text blocks",
            f"{text_length} extracted characters",
        ],
    )


# ---------------------------------------------------------------------------
# Page analysis
# ---------------------------------------------------------------------------

def analyze_page(
    page: pymupdf.Page,
    page_number: int,
) -> PageAnalysis:
    """Analyze one PDF page."""

    text_blocks = _extract_text_blocks(
        page,
        page_number,
    )

    image_blocks = _extract_image_blocks(
        page,
        page_number,
    )

    all_blocks = text_blocks + image_blocks

    text_length = sum(
        len(block.text)
        for block in text_blocks
    )

    signals = [
        _text_signal(
            text_blocks,
            text_length,
        ),
        _table_signal(
            text_blocks,
        ),
        _multi_column_signal(
            text_blocks,
            float(page.rect.width),
        ),
        _list_signal(
            text_blocks,
        ),
    ]

    content_types: list[str] = []

    text_signal = next(
        signal
        for signal in signals
        if signal.name == "text"
    )

    table_signal = next(
        signal
        for signal in signals
        if signal.name == "table_like"
    )

    column_signal = next(
        signal
        for signal in signals
        if signal.name == "multi_column"
    )

    list_signal = next(
        signal
        for signal in signals
        if signal.name == "list_like"
    )

    if text_signal.confidence >= 0.2:
        content_types.append("text")

    if image_blocks:
        content_types.append("image")

    if table_signal.confidence >= 0.55:
        content_types.append("table_like")

    if column_signal.confidence >= 0.55:
        content_types.append("multi_column")

    if list_signal.confidence >= 0.35:
        content_types.append("list_like")

    if not content_types:
        content_types.append("empty")

    return PageAnalysis(
        page_number=page_number,
        width=float(page.rect.width),
        height=float(page.rect.height),
        content_types=content_types,
        blocks=all_blocks,
        image_count=len(image_blocks),
        text_length=text_length,
        layout_signals=signals,
        metadata={
            "text_block_count": len(text_blocks),
            "total_block_count": len(all_blocks),
        },
    )


def analyze_pdf(
    pdf_path: str,
) -> list[PageAnalysis]:
    """Analyze every page in a PDF."""

    analyses: list[PageAnalysis] = []

    with pymupdf.open(pdf_path) as document:

        for page_number, page in enumerate(
            document,
            start=1,
        ):
            analyses.append(
                analyze_page(
                    page,
                    page_number,
                )
            )

    return analyses
