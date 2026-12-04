"""
Splits the TBK text into articles and saves the rental provisions (articles 299-356) as JSON.
Also extracts each article's heading hierarchy, for example:
  "Genel olarak" -> ["Kiracının borçları", "Kira bedelini ödeme borcu", "Genel olarak"]
Usage (from the backend folder):  python -m scripts.parse_articles
"""
import json
import re
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
TXT_PATH = BACKEND_DIR / "data" / "raw" / "tbk.txt"
JSON_PATH = BACKEND_DIR / "data" / "tbk_rental_articles.json"

# Scope: general provisions on rental contracts (299-338)
# and special provisions for residential and roofed business premises (339-356).
FIRST_ARTICLE = 299
LAST_ARTICLE = 356
RESIDENTIAL_FIRST_ARTICLE = 339

# Matches lines such as "MADDE 299- Kira sözleşmesi...".
ARTICLE_PATTERN = re.compile(r"^MADDE\s+(\d+)\s*[-–]\s*(.*)$")

# Ordered headings such as "A. Tanımı", "II. Kiraya verenin borçları", "1. Genel olarak", "a. ...".
# Group 1 is the marker ("A", "II", "1", "a"), group 2 the heading itself.
ORDERED_HEADING_PATTERN = re.compile(r"^([A-ZÇĞİÖŞÜ]|[IVXL]+|\d+|[a-zçğıöşü])\.\s+(.+)$")

# Roman numerals: I, II, III, IV, V, VI...
ROMAN_NUMERAL_PATTERN = re.compile(r"^[IVX]+$")


def is_heading(line, previous_line):
    """Guesses whether a line is a heading rather than article text."""
    if len(line) > 80:
        return False
    if ORDERED_HEADING_PATTERN.match(line):
        return True
    if line.isupper():
        return True
    if previous_line is not None and previous_line.isupper():
        return True
    return False


def split_trailing_headings(body):
    """Cuts heading lines off the end of an article body; they belong to the NEXT article."""
    headings = []
    while len(body) > 1:
        if is_heading(body[-1], body[-2]):
            headings.insert(0, body.pop())
        else:
            break
    return body, headings


def merge_paragraphs(lines):
    """Re-joins sentences that the PDF broke across lines."""
    paragraphs = []
    for line in lines:
        if paragraphs and not paragraphs[-1].endswith((".", ":")):
            paragraphs[-1] += " " + line
        else:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def clean_heading(text):
    """Removes a trailing footnote number (extra safety; footnotes are already removed from the PDF text)."""
    return re.sub(r"\d+$", "", text).strip()


def heading_level(marker, previous_level):
    """
    Finds a heading's level in the hierarchy from its marker:
      A, B, C, Ç... -> 1     I, II, III, IV... -> 2
      1, 2, 3...    -> 3     a, b, c...        -> 4
    "I" can be a letter (after H) or a Roman numeral. Roman "I" is always the FIRST
    child of a lettered heading, so it comes right after one.
    """
    if marker.isdigit():
        return 3
    if marker.islower():
        return 4
    if marker == "I":
        return 2 if previous_level == 1 else 1
    if ROMAN_NUMERAL_PATTERN.match(marker):
        return 2
    return 1


def update_hierarchy(hierarchy, heading_lines):
    """
    Reads the heading lines in front of an article and updates the hierarchy dict.
    Returns True if at least one ordered heading was found.
    """
    found = False
    previous_level = None
    for line in heading_lines:
        if line.isupper():
            # "DÖRDÜNCÜ BÖLÜM", "BİRİNCİ AYIRIM" -> new section, numbering restarts.
            hierarchy.clear()
            previous_level = None
            continue
        match = ORDERED_HEADING_PATTERN.match(line)
        if not match:
            continue  # Section names such as "Kira Sözleşmesi" are not part of the hierarchy.

        level = heading_level(match.group(1), previous_level)
        hierarchy[level] = clean_heading(match.group(2))
        # Remove deeper headings from the previous branch: we moved to a new branch.
        for deeper in [lvl for lvl in hierarchy if lvl > level]:
            del hierarchy[deeper]

        previous_level = level
        found = True
    return found


def main():
    # 1) Split into lines; drop empty lines and stand-alone page numbers.
    lines = []
    for line in TXT_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.isdigit():
            lines.append(line)

    # 2) Find where each "MADDE n-" line is and which number it has.
    starts = []
    for i, line in enumerate(lines):
        match = ARTICLE_PATTERN.match(line)
        if match:
            starts.append((i, int(match.group(1)), match.group(2)))

    # 3) Process articles in order, updating the heading hierarchy along the way.
    articles = {}
    hierarchy = {}
    current_headings = []
    for k, (line_no, article_no, first_line) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        body = [first_line] + lines[line_no + 1 : end]
        body, next_headings = split_trailing_headings(body)

        heading_found = update_hierarchy(hierarchy, current_headings)
        heading_path = [hierarchy[lvl] for lvl in sorted(hierarchy)]

        if article_no in articles:
            print(f"WARNING: article {article_no} found more than once; the first one is kept.")
        else:
            articles[article_no] = {
                "heading_found": heading_found,
                "heading_path": heading_path,
                "text": merge_paragraphs(body),
            }
        current_headings = next_headings

    # 4) Keep only the rental articles and check them.
    rental_articles = []
    for no in range(FIRST_ARTICLE, LAST_ARTICLE + 1):
        if no not in articles:
            print(f"ERROR: article {no} not found!")
            continue
        article = articles[no]
        if not article["heading_found"]:
            print(f"WARNING: no heading found for article {no}.")
        # Section names are legal text shown to users, so they stay in Turkish.
        section = "Konut ve çatılı işyeri kiraları" if no >= RESIDENTIAL_FIRST_ARTICLE else "Genel hükümler"
        rental_articles.append({
            "article_no": no,
            "title": article["heading_path"][-1] if article["heading_path"] else "",
            "heading_path": article["heading_path"],
            "section": section,
            "text": article["text"],
        })

    # 5) Save as JSON.
    JSON_PATH.write_text(json.dumps(rental_articles, ensure_ascii=False, indent=2), encoding="utf-8")

    # 6) Report: print every article's heading path.
    print(f"Articles found in the code: {len(articles)}")
    print(f"Rental articles saved: {len(rental_articles)} / {LAST_ARTICLE - FIRST_ARTICLE + 1}")
    print(f"File: {JSON_PATH}")
    print("-" * 60)
    for article in rental_articles:
        print(f"{article['article_no']} | {' > '.join(article['heading_path'])}")


if __name__ == "__main__":
    main()
