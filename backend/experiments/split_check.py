"""
Experiment 16: how do real contract files split into clauses? Reads every PDF, Word and text file in a
folder, exactly as the website does, and prints the clause ids it would analyze. No AI, no API call.
Keep the files outside the repository: templates downloaded from websites belong to those sites.

Usage (from the backend folder):
  python -m experiments.split_check C:\\Users\\Msi\\Desktop\\kira-sablonlari
"""
import sys
from pathlib import Path

from app.contract import looks_like_commercial_lease, looks_like_rental_contract, split_into_clauses
from app.extraction import ExtractionError, extract_text
from app.masking import mask_personal_data


def describe(ids):
    """"Genel 1-16, Özel 1-12" for a tidy result; odd ids are listed as they are."""
    parts, start, previous = [], None, None
    for clause_id in ids + [None]:
        section, _, number = (clause_id or "").rpartition(" ")
        key = (section, int(number) if number.isdigit() else None)
        if previous and key[1] is not None and key[0] == previous[0] and previous[1] is not None and key[1] == previous[1] + 1:
            previous = key
            continue
        if start:
            label = f"{start[0]} ".lstrip() + (f"{start[1]}-{previous[1]}" if previous != start else str(start[1]))
            parts.append(label)
        if clause_id and key[1] is None:
            parts.append(clause_id)
            start = previous = None
        else:
            start = previous = key if clause_id else None
    return ", ".join(parts)


def main(folder):
    for path in sorted(Path(folder).iterdir()):
        if not path.is_file():
            continue
        try:
            text = extract_text(path.name, path.read_bytes())
        except ExtractionError as error:
            print(f"{path.name}\n   not read: {error}\n")
            continue
        ids = [c["clause_id"] for c in split_into_clauses(mask_personal_data(text))]
        notes = []
        if not looks_like_rental_contract(text):
            notes.append("NOT A RENTAL CONTRACT")
        if looks_like_commercial_lease(text):
            notes.append("commercial lease")
        print(f"{path.name}\n   {len(ids)} clauses: {describe(ids)}" + (f"   [{', '.join(notes)}]" if notes else "") + "\n")


if __name__ == "__main__":
    main(sys.argv[1])