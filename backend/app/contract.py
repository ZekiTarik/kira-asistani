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

# Clause starts such as "1- ...", "1. ...", "1) ...", "Madde 1 - ...".
CLAUSE_START = re.compile(r"^\s*(?:madde\s*)?(\d+)\s*[-.)–]\s*(.*)$", re.IGNORECASE)


def split_into_clauses(text):
    """
    Splits contract text into numbered clauses.
    Upper-case section headings ("GENEL KOŞULLAR") are prefixed to the clause id: "Genel 3".
    If no numbered clauses are found, each paragraph becomes a clause.
    """
    clauses = []
    section = ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = CLAUSE_START.match(line)
        if match:
            clause_id = f"{section} {match.group(1)}".strip()
            clauses.append({"clause_id": clause_id, "text": match.group(2)})
        elif line.isupper() and len(line) < 60:
            section = line.split()[0].capitalize()  # "GENEL KOŞULLAR" -> "Genel"
        elif clauses:
            clauses[-1]["text"] += " " + line  # Continuation of the previous clause.

    if not clauses:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        clauses = [{"clause_id": str(i), "text": p} for i, p in enumerate(paragraphs, start=1)]
    return clauses


def analyze_contract(text, retriever):
    """
    Returns ([{"clause_id", "text", "analysis"}, ...], actual model version).
    retriever: a ready LawRetriever instance.
    """
    # KVKK: personal data is masked before the text is sent to any external service.
    text = mask_personal_data(text)
    clauses = split_into_clauses(text)

    candidate_lists = retriever.search_many([c["text"] for c in clauses])
    for clause, candidates in zip(clauses, candidate_lists):
        clause["articles"] = candidates

    results = {}
    model_version = None
    for i in range(0, len(clauses), BATCH_SIZE):
        batch = clauses[i : i + BATCH_SIZE]
        batch_results, model_version = analyze_clauses_batch(batch)
        results.update(batch_results)

        # Safety net: if the LLM skipped a clause, evaluate it on its own.
        for clause in batch:
            if clause["clause_id"] not in results:
                print(f"   {clause['clause_id']} missing from batch response, analyzing it alone...")
                analysis, model_version = analyze_clause(clause["text"], clause["articles"])
                results[clause["clause_id"]] = analysis

    return (
        [{"clause_id": c["clause_id"], "text": c["text"], "analysis": results[c["clause_id"]]} for c in clauses],
        model_version,
    )
