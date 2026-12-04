"""
Converts the TBK PDF into a plain-text file.
Footnotes and footnote markers are removed because they are set in a smaller font than the body text.
Usage (from the backend folder):  python -m scripts.pdf_to_text
"""
from pathlib import Path

import pdfplumber

BACKEND_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BACKEND_DIR / "data" / "raw" / "tbk.pdf"
TXT_PATH = BACKEND_DIR / "data" / "raw" / "tbk.txt"

# Measured with scripts/font_sizes.py: body text is 12 pt, footnotes 11 pt,
# footnote markers 7-9 pt. Characters below this threshold are removed.
FONT_SIZE_THRESHOLD = 11.5


def is_body_text(obj):
    """Keep non-character objects (lines, boxes); keep characters at or above the threshold."""
    return obj["object_type"] != "char" or obj["size"] >= FONT_SIZE_THRESHOLD


def is_small_text(obj):
    """Characters to remove: those below the threshold."""
    return obj["object_type"] == "char" and obj["size"] < FONT_SIZE_THRESHOLD


def main():
    page_texts = []

    with pdfplumber.open(PDF_PATH) as pdf:
        print(f"PDF opened: {len(pdf.pages)} pages")

        for page_no, page in enumerate(pdf.pages, start=1):
            # Extract text from a view of the page that only contains body text.
            text = page.filter(is_body_text).extract_text() or ""
            page_texts.append(text)

            # For verification: print what was removed from this page.
            removed = page.filter(is_small_text).extract_text() or ""
            if removed.strip():
                print(f"\n--- Page {page_no}: removed small text ---")
                print(removed)

    full_text = "\n".join(page_texts)
    TXT_PATH.write_text(full_text, encoding="utf-8")

    print(f"\nText saved: {TXT_PATH}")
    print(f"Total characters: {len(full_text):,}")


if __name__ == "__main__":
    main()
