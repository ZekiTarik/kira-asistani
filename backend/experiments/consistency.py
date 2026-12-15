"""
Experiment 10: does the same clause get the same label when the same contract is analyzed again?
Compares saved runs of experiments.eval_contracts (same model, prompt and settings) clause by clause.

Usage (from the backend folder):
  python -m experiments.eval_contracts --run 2      # a second run of every contract, saved separately
  python -m experiments.eval_contracts --run 3
  python -m experiments.consistency --configs p1-low p2-low low-run2 low-run3   # saved runs to compare
"""
import argparse
from collections import Counter

import app.gemini_client as gemini_client
from app.analysis import BATCH_PROMPT_VERSION
from experiments.common import load_results, result_key
from experiments.eval_contracts import load_contracts, source_of

FLAGGED = {"red", "yellow"}

KINDS = {
    "stable": "Same label in every run",
    "severity": "Red <-> yellow (still flagged)",
    "detection": "Flagged in one run, not in another",
    "scope": "Green <-> out of scope",
}


def classify_labels(labels):
    """How the labels of one clause differ across runs: one of the keys of KINDS."""
    distinct = set(labels)
    if len(distinct) == 1:
        return "stable"
    if not distinct & FLAGGED:
        return "scope"
    if distinct <= FLAGGED:
        return "severity"
    return "detection"


def main():
    parser = argparse.ArgumentParser(description="Compare repeated runs of the contract evaluation.")
    parser.add_argument(
        "--configs", nargs="+", default=["low", "low-run2", "low-run3"],
        help="settings names of the saved runs to compare (as eval_contracts prints them)",
    )
    args = parser.parse_args()

    results = load_results()
    model = gemini_client.TEXT_MODEL
    counts = Counter()
    changes = []
    for contract in load_contracts():
        for clause in contract["clauses"]:
            source = source_of(contract, clause["clause_id"])
            records = [results.get(result_key(source, model, BATCH_PROMPT_VERSION, config))
                       for config in args.configs]
            if None in records:
                continue  # not analyzed in every run
            labels = [r["risk"] for r in records]
            kind = classify_labels(labels)
            counts[kind] += 1
            if kind != "stable":
                changes.append((kind, source, clause["risk_label"], labels))

    total = sum(counts.values())
    print(f"Model: {model} | Batch prompt version: {BATCH_PROMPT_VERSION} | Runs: {', '.join(args.configs)}\n")
    for kind, name in KINDS.items():
        print(f"  {name:<38} {counts[kind]:>3} / {total}")
    if changes:
        print("\nClauses whose label changed:")
        for kind, source, gold, labels in sorted(changes):
            print(f"  [{kind}] {source}: label {gold}, runs {' / '.join(labels)}")


if __name__ == "__main__":
    main()