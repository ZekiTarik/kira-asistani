"""
Analyzes a whole rental contract:
  1. Mask personal data (nothing personal reaches an external service)
  2. Split the text into clauses
  3. Find the relevant law articles for every clause (batched search)
  4. Let the LLM evaluate the clauses in batches
  5. If the LLM skipped a clause, evaluate it on its own
"""
import re

from app.analysis import analyze_clause, analyze_clauses_batch
from app.masking import mask_personal_data

BATCH_SIZE = 10  # Number of clauses evaluated per request.


class ContractTooLong(ValueError):
    """Raised when a contract has more clauses than allowed."""

# Words that appear in every rental contract: kira, kiracı, kiralayan, kiralanan, kiraya veren,
# and the older terms müstecir (tenant), mecur (the rented property) and icar (lease).
RENTAL_TERMS = re.compile(r"\b(?:kira\w*|müstecir\w*|mecur\w*|icar\w*)", re.IGNORECASE)
LONG_TEXT_CHARS = 1000


def looks_like_rental_contract(text):
    """
    A quick check without AI, so a whole document of another kind (an employment contract,
    a random PDF) is refused before it uses several API calls.
    Short texts always pass: a user may paste a single clause that names no party
    ("Kapılar ve pencereler sağlam teslim edilmiştir."), and it costs at most one call.
    Longer texts need at least three rental terms, since other contracts may mention rent
    once (for example a housing allowance in an employment contract).
    """
    if len(text) < LONG_TEXT_CHARS:
        return True
    return len(RENTAL_TERMS.findall(text)) >= 3


# Clause starts such as "1- ...", "1. ...", "1) ...", "Madde 1 - ...".
CLAUSE_START = re.compile(r"^\s*(?:madde\s*)?(\d+)\s*[-.)–]\s*(.*)$", re.IGNORECASE)

# A clause number in the middle of a line, after the end of a sentence: "... zorundadır. 3- Kiracı ...".
# The number must be followed by an upper-case letter; split_into_clauses also checks that it is
# the NEXT number, so "15 gün" or "5. madde" inside a sentence is never treated as a clause start.
INLINE_CLAUSE_START = re.compile(r"(?<=[.;:])\s+(\d+)\s*[-.)–]\s*(?=[A-ZÇĞİÖŞÜ])")

# The closing statement of a contract: "İşbu Sözleşme; 21 genel ve 8 özel koşuldan ibaret olup ...
# 2 nüsha olarak imza altına alınmıştır." It is followed by the signature lines.
CLOSING_START = re.compile(r"^[İI]ş\s?bu\s+sözleşme\b", re.IGNORECASE)
CLOSING_WORDS = re.compile(r"imza|nüsha", re.IGNORECASE)


def _is_closing_statement(lines, i):
    """True if lines[i] starts the closing statement (checked together with the next two lines)."""
    if not CLOSING_START.match(lines[i]):
        return False
    following = " ".join(lines[i : i + 3])
    return bool(CLOSING_WORDS.search(following))


def _split_inline_clauses(clause_id, number, text):
    """Splits "... zorundadır. 3- Kiracı ..." into separate clauses, if 3 is the next number."""
    prefix = clause_id[: -len(str(number))]  # "Genel 2" -> "Genel "
    parts = []
    while True:
        expected = number + 1
        match = next((m for m in INLINE_CLAUSE_START.finditer(text) if int(m.group(1)) == expected), None)
        if match is None:
            break
        parts.append({"clause_id": f"{prefix}{number}", "number": number, "text": text[: match.start()].strip()})
        number, text = expected, text[match.end():]
    parts.append({"clause_id": f"{prefix}{number}", "number": number, "text": text.strip()})
    return parts


def split_into_clauses(text):
    """
    Splits contract text into numbered clauses.
    Upper-case section headings ("GENEL KOŞULLAR") are prefixed to the clause id: "Genel 3".
    A clause number in the middle of a line is also a clause start if it is the next number.
    The closing statement ("İşbu Sözleşme ... imza altına alınmıştır") and signatures are left out.
    If no numbered clauses are found, each paragraph becomes a clause.
    """
    clauses = []
    section = ""
    in_closing = False
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for i, line in enumerate(lines):
        match = CLAUSE_START.match(line)
        if match:
            in_closing = False
            number = int(match.group(1))
            clause_id = f"{section} {number}".strip()
            clauses.append({"clause_id": clause_id, "number": number, "text": match.group(2)})
        elif line.isupper() and len(line) < 60:
            in_closing = False
            section = line.split()[0].capitalize()  # "GENEL KOŞULLAR" -> "Genel"
        elif in_closing:
            continue  # rest of the closing statement and the signature lines
        elif clauses and _is_closing_statement(lines, i):
            in_closing = True
        elif clauses:
            clauses[-1]["text"] += " " + line  # Continuation of the previous clause.

    # Second pass: split clauses that Word (or a copy-paste) merged into one line.
    clauses = [
        part
        for clause in clauses
        for part in _split_inline_clauses(clause["clause_id"], clause["number"], clause["text"])
    ]
    for clause in clauses:
        del clause["number"]  # only needed while splitting

    if not clauses:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        clauses = [{"clause_id": str(i), "text": p} for i, p in enumerate(paragraphs, start=1)]
    return clauses

def analyze_contract(
    text, retriever, *, max_clauses=None, quick=False, use_fallback=False, cache_queries=True
):
    """
    Returns ([{"clause_id", "text", "analysis"}, ...], actual model version).
    retriever: a ready LawRetriever instance.
    max_clauses: if set, longer contracts raise ContractTooLong before any API call.
    quick / use_fallback: see gemini_client.generate_json (the API turns both on).
    cache_queries: False for real users, so their clauses are never written to the disk cache.
    """
    # KVKK: personal data is masked before the text is sent to any external service.
    text = mask_personal_data(text)
    clauses = split_into_clauses(text)
    if max_clauses is not None and len(clauses) > max_clauses:
        raise ContractTooLong(f"{len(clauses)} clauses found; the limit is {max_clauses}.")

    candidate_lists = retriever.search_many(
        [c["text"] for c in clauses], quick=quick, save_to_cache=cache_queries
    )
    for clause, candidates in zip(clauses, candidate_lists):
        clause["articles"] = candidates

    options = {"quick": quick, "use_fallback": use_fallback}
    results = {}
    model_version = None
    for i in range(0, len(clauses), BATCH_SIZE):
        batch = clauses[i : i + BATCH_SIZE]
        batch_results, model_version = analyze_clauses_batch(batch, **options)
        results.update(batch_results)

        # Safety net: if the LLM skipped a clause, evaluate it on its own.
        for clause in batch:
            if clause["clause_id"] not in results:
                print(f"   {clause['clause_id']} missing from batch response, analyzing it alone...")
                analysis, model_version = analyze_clause(clause["text"], clause["articles"], **options)
                results[clause["clause_id"]] = analysis

    return (
        [{"clause_id": c["clause_id"], "text": c["text"], "analysis": results[c["clause_id"]]} for c in clauses],
        model_version,
    )