import re


def _normalize_text(text: str) -> str:
    """Normalize whitespace while preserving meaningful line boundaries."""

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = []

    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()

        if line:
            lines.append(line)
        elif lines and lines[-1] != "":
            lines.append("")

    return "\n".join(lines).strip()


def _split_large_section(
    section: str,
    chunk_size: int,
    overlap: int,
) -> list[str]:
    """Split a large section at word boundaries.

    Used as a fallback when a paragraph or section is too long to embed
    efficiently.  The overlap carries a small amount of context from the
    end of one chunk into the start of the next.
    """

    words = section.split()

    if not words:
        return []

    chunks = []
    start = 0

    while start < len(words):
        current = []
        length = 0
        end = start

        while end < len(words):
            word = words[end]
            extra = len(word) if not current else len(word) + 1

            if current and length + extra > chunk_size:
                break

            current.append(word)
            length += extra
            end += 1

        if not current:
            current.append(words[end])
            end += 1

        chunk = " ".join(current).strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(words):
            break

        # Approximate character overlap using words.
        overlap_length = 0
        overlap_start = end

        for i in range(end - 1, start - 1, -1):
            extra = len(words[i]) + (1 if i < end - 1 else 0)

            if overlap_length + extra > overlap:
                break

            overlap_length += extra
            overlap_start = i

        start = overlap_start

    return chunks


def _split_by_paragraphs(text: str) -> list[str]:
    """Split documents at blank-line paragraph boundaries.

    This is a generic strategy that works for continuous prose, CVs,
    reports, articles and any document where PyMuPDF has produced
    paragraph-separated text.
    """

    return [
        section.strip()
        for section in re.split(r"\n\s*\n", text)
        if section.strip()
    ]


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 200,
) -> list[str]:
    """Create retrieval-friendly chunks from extracted document text.

    Strategy:
    1. Normalize the extracted text.
    2. Split at blank-line paragraph boundaries.
    3. Split only oversized paragraphs at word boundaries with overlap.

    This function is generic and does not contain rules for specific
    documents, filenames, heading patterns or known content types.

    Known limitation: table rows are not yet treated as independent chunks.
    Structure-aware table chunking will be added in a later phase once the
    generic table reconstruction pipeline is integrated.
    """

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0:
        raise ValueError("Overlap cannot be negative.")

    if overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size.")

    text = _normalize_text(text)

    sections = _split_by_paragraphs(text)

    chunks = []

    for section in sections:
        if len(section) <= chunk_size:
            chunks.append(section)
        else:
            chunks.extend(
                _split_large_section(
                    section,
                    chunk_size,
                    overlap,
                )
            )

    return [chunk.strip() for chunk in chunks if chunk.strip()]