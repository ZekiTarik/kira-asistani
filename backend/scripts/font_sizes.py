"""
Counts how many characters of each font size appear in the PDF.
Purpose: learn the size of the body text and of the footnotes to choose the right threshold.
Usage (from the backend folder):  python -m scripts.font_sizes
"""
from collections import Counter
from pathlib import Path

import pdfplumber

PDF_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "tbk.pdf"


def main():
    sizes = Counter()  # Counter: a dict that counts how often each value occurs.

    with pdfplumber.open(PDF_PATH) as pdf:
        for page in pdf.pages:
            for char in page.chars:  # Every character on the page, with its size and position.
                sizes[round(char["size"], 1)] += 1

    # Print from the most common size to the least common.
    for size, count in sizes.most_common():
        print(f"{size:>5} pt : {count:>8,} chars")


if __name__ == "__main__":
    main()
