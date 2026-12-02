import re
from dataclasses import dataclass, field


@dataclass
class DocumentElement:
    """Represents one logical element detected in a PDF."""

    element_type: str
    content: str
    page_number: int
    metadata: dict = field(default_factory=dict)


def _clean_text(text: str) -> str:
    """Clean extracted text while preserving useful line structure."""

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = []

    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()

        if line:
            lines.append(line)

    return "\n".join(lines).strip()


def analyze_page(
    page_number: int,
    text: str,
) -> list[DocumentElement]:
    """
    Analyze text extracted from one PDF page.

    This is the initial text-analysis layer.
    Table/image detection will be added separately.
    """

    cleaned_text = _clean_text(text)

    if not cleaned_text:
        return []

    elements = []

    # Detect simple headings.
    lines = cleaned_text.split("\n")

    current_text = []

    for line in lines:

        # Heading-like lines:
        # - short lines
        # - numbered headings
        # - common section headings
        is_heading = (
            len(line) <= 100
            and (
                re.match(r"^\d+[\.\)]\s+\S+", line)
                or re.match(r"^(Chapter|Section|Abstract|Introduction|Conclusion|References)\b", line, re.IGNORECASE)
            )
        )

        if is_heading:

            if current_text:
                content = "\n".join(current_text).strip()

                if content:
                    elements.append(
                        DocumentElement(
                            element_type="text",
                            content=content,
                            page_number=page_number,
                        )
                    )

                current_text = []

            elements.append(
                DocumentElement(
                    element_type="heading",
                    content=line,
                    page_number=page_number,
                )
            )

        else:
            current_text.append(line)

    if current_text:
        content = "\n".join(current_text).strip()

        if content:
            elements.append(
                DocumentElement(
                    element_type="text",
                    content=content,
                    page_number=page_number,
                )
            )

    return elements


def analyze_pdf_text(pages: list[str]) -> list[DocumentElement]:
    """
    Analyze all extracted PDF pages and return structured elements.
    """

    elements = []

    for page_number, page_text in enumerate(pages, start=1):
        page_elements = analyze_page(
            page_number,
            page_text,
        )

        elements.extend(page_elements)

    return elements
