"""
Test script for Phase 2: generic extraction and chunking.

Run from the project root with:
    python -m tests.test_extraction

This script does NOT start the FastAPI server.  It calls the service
functions directly to verify extraction and chunking results.
"""

import sys
import textwrap
from pathlib import Path

# Make backend importable from the project root.
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.services.document_service import extract_text_from_pdf
from backend.services.chunking_service import chunk_text


# ---------------------------------------------------------------------------
# PDF paths
# ---------------------------------------------------------------------------

UPLOADS = Path("data/uploads")

PDFS = {
    "Resume (Nikhitha_Accenture)": UPLOADS / "1b051850eb514d0b89016d854c43dc4d_Nikhitha_Accenture.pdf",
    "Flutter Project List": UPLOADS / "165befeb8adc4414ba2264561f2b6720_Flutter Project List.pdf",
    "India and Culture": UPLOADS / "1a8bed6713b74a9e96c619d2b48f298e_India_and_its_Culture_3_Page_Updated.pdf",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

DIVIDER = "=" * 72


def section(title: str) -> None:
    print(f"\n{DIVIDER}")
    print(f"  {title}")
    print(DIVIDER)


def show_text_sample(label: str, text: str, chars: int = 800) -> None:
    """Print the first and last portion of extracted text."""
    if not text:
        print(f"[{label}]  EMPTY — no text extracted")
        return

    print(f"\n--- {label} ---")
    print(f"Total characters extracted: {len(text)}")

    head = text[:chars]
    print("\n[First ~800 chars]")
    print(textwrap.indent(head, "  "))

    if len(text) > chars:
        tail = text[-400:]
        print("\n[Last ~400 chars]")
        print(textwrap.indent(tail, "  "))


def show_chunks(chunks: list[str]) -> None:
    print(f"\nTotal chunks: {len(chunks)}")

    for i, chunk in enumerate(chunks[:5], start=1):
        preview = chunk[:200].replace("\n", "↵")
        print(f"  Chunk {i:2d}  ({len(chunk)} chars)  {preview!r}")

    if len(chunks) > 5:
        print(f"  ... and {len(chunks) - 5} more chunks")


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

def test_pdf(name: str, path: Path) -> None:
    section(f"PDF: {name}")

    if not path.exists():
        print(f"  ERROR: file not found at {path}")
        return

    # ---- Extraction ----
    print("\n[1] Extraction")
    try:
        text = extract_text_from_pdf(str(path))
        show_text_sample("Extracted text", text)
    except Exception as exc:
        print(f"  EXTRACTION ERROR: {exc}")
        return

    # ---- Chunking ----
    print("\n[2] Chunking  (chunk_size=1000, overlap=200)")
    try:
        chunks = chunk_text(text)
        show_chunks(chunks)
    except Exception as exc:
        print(f"  CHUNKING ERROR: {exc}")
        return

    # ---- Observations ----
    print("\n[3] Observations")

    if not text.strip():
        print("  WARNING: extracted text is empty")
    else:
        lines = [l for l in text.split("\n") if l.strip()]
        print(f"  Non-empty lines: {len(lines)}")

    if not chunks:
        print("  WARNING: no chunks produced")
    else:
        sizes = [len(c) for c in chunks]
        print(f"  Chunk sizes — min: {min(sizes)}, max: {max(sizes)}, avg: {sum(sizes)//len(sizes)}")


def main() -> None:
    print("\nGeneric Extraction and Chunking Test")
    print("=====================================")
    print("Uses the new document_service.py and chunking_service.py.")
    print("No document-specific rules are active.\n")

    for name, path in PDFS.items():
        test_pdf(name, path)

    print(f"\n{DIVIDER}")
    print("  All tests complete.")
    print(DIVIDER)


if __name__ == "__main__":
    main()
