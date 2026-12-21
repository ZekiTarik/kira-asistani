"""
Experiment 15: where do the expected TBK articles rank for each labelled clause?
No API call: it reads the query vectors that earlier evaluation runs cached
(data/cache), so run experiments/eval_contracts.py first if a clause is missing.

Usage (from the backend folder):
  python -m experiments.retrieval_recall
"""
import numpy as np

from app.contract import split_into_clauses
from app.masking import mask_personal_data
from app.retrieval import CACHE_PATH, LawRetriever, query_text, _unit_length
from experiments.common import CONTRACTS_PATH, TEMPLATE_SET_PATH, load_json

SHOWN_K = (5, 6, 7, 8)


def best_rank(ranking, expected):
    """1-based position of the first expected article in the ranking; None if none is ranked."""
    positions = [ranking.index(no) + 1 for no in expected if no in ranking]
    return min(positions) if positions else None


def recall_at(ranks, k):
    """Number of clauses whose best expected article is among the first k."""
    return sum(1 for rank in ranks if rank is not None and rank <= k)


def labelled_clauses():
    """(contract name, clause id, text as searched, expected articles) for every clause with expected articles."""
    items = [("template", c["source"], c["text"], c["expected_articles"]) for c in load_json(TEMPLATE_SET_PATH)]
    for contract in load_json(CONTRACTS_PATH):
        labels = {c["clause_id"]: c for c in contract["clauses"]}
        for clause in split_into_clauses(mask_personal_data(contract["text"])):
            label = labels.get(clause["clause_id"])
            if label:
                items.append((contract["name"], clause["clause_id"], clause["text"], label["expected_articles"]))
    return [item for item in items if item[3]]


def main():
    cache = load_json(CACHE_PATH)
    retriever = LawRetriever()
    rows, missing = [], []
    for name, clause_id, text, expected in labelled_clauses():
        vector = cache.get(f"query|{query_text(text)}")
        if vector is None:
            missing.append(f"{name} / {clause_id}")
            continue
        ranking = retriever.rank_articles(_unit_length(np.array([vector]))[0])
        rows.append((name, clause_id, expected, best_rank(ranking, expected), ranking[:8]))

    ranks = [row[3] for row in rows]
    print(f"Clauses with expected articles: {len(rows)}")
    for k in SHOWN_K:
        print(f"  An expected article among the first {k}:  {recall_at(ranks, k)}/{len(rows)}")
    print("\nClauses whose expected articles are not in the first 5:")
    for name, clause_id, expected, rank, top in sorted(rows, key=lambda r: -(r[3] or 99)):
        if rank is None or rank > 5:
            print(f"  {name} / {clause_id}: expected {expected}, best at {rank}, first 8: {top}")
    if missing:
        print(f"\nNo cached query vector (run eval_contracts first): {', '.join(missing)}")


if __name__ == "__main__":
    main()