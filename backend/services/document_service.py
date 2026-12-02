import pymupdf


def _extract_layout_text(page) -> str:
    """Extract text from one PDF page while preserving visual reading order.

    Blocks are sorted by their vertical position first, then by horizontal
    position, so that text flows naturally from top to bottom and left to
    right.  This is a generic approach that works for text-heavy pages,
    headings, and simple one-column layouts.

    Limitation: this produces a flat string.  Table structure, multi-column
    layouts and the spatial relationships between cells are not preserved at
    this stage.  Table-aware extraction will be added in a later phase.
    """

    blocks = page.get_text("blocks")

    # Sort blocks: top to bottom, then left to right within the same row.
    blocks.sort(
        key=lambda block: (
            round(block[1], 1),
            block[0],
        )
    )

    page_text = []

    for block in blocks:
        text = block[4].strip()

        if text:
            page_text.append(text)

    return "\n".join(page_text)


def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from every page of a PDF.

    Each page is processed with the generic layout-order extractor.
    Pages are joined with a blank line so that paragraph splitting in the
    chunking layer can treat page boundaries as natural section breaks.

    This function applies the same algorithm to every PDF regardless of its
    content.  It does not contain rules for specific documents, filenames,
    table headers, column positions or known content patterns.

    Known limitation: table structure is flattened into plain text.
    Structured table extraction will replace this for table-heavy pages
    once the generic table reconstruction pipeline is integrated.
    """

    extracted_pages = []

    with pymupdf.open(file_path) as document:

        for page in document:
            page_text = _extract_layout_text(page)

            if page_text:
                extracted_pages.append(page_text)

    return "\n\n".join(extracted_pages)