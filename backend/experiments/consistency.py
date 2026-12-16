"""
Experiment 10: does the same clause get the same label when the same contract is analyzed again?
Compares saved runs of experiments.eval_contracts (same model, prompt and settings) clause by clause.
Experiment 10b: would a majority vote over several analyses be more accurate and more stable?
It is simulated from the saved runs, with no API call.

Usage (from the backend folder):
  python -m experiments.eval_contracts --run 2      # a second run of every contract, saved separately
  python -m experiments.eval_contracts --run 3
  python -m experiments.consistency --configs p1-low p2-low low-run2 low-run3   # saved runs to compare
  python -m experiments.consistency --configs ... --vote 3 5   # also simulate majority votes of 3 and 5
"""
import argparse
from collections import Counter
from itertools import combinations

import app.gemini_client as gemini_client
from app.analysis import BATCH_PROMPT_VERSION
from experiments.common import ACCEPTED_RISKS, load_results, result_key
from experiments.eval_contracts import load_contracts, source_of

FLAGGED = {"red", "yellow"}

# From the most to the least cautious answer for a tenant; used to break ties in a vote.
CAUTION_ORDER = ["red", "yellow", "out_of_scope", "green"]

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


def majority_label(labels):
    """The most common label; a tie goes to the more cautious label (see CAUTION_ORDER)."""
    counts = Counter(labels)
    top = max(counts.values())
    return min((label for label, count in counts.items() if count == top), key=CAUTION_ORDER.index)


def stability(answers):
    """Share of the answers that equal the most common one: 1.0 if every analysis agrees."""
    return Counter(answers).most_common(1)[0][1] / len(answers)


def answers_with_vote(labels, size):
    """Every answer a majority vote of `size` analyses could give, one per combination of saved runs."""
    if size == 1:
        return list(labels)
    return [majority_label(combo) for combo in combinations(labels, size)]


def load_labels(configs):
    """[(source, gold label, [label of each run])] for the clauses analyzed in every run."""
    results = load_results()
    model = gemini_client.TEXT_MODEL
    rows = []
    for contract in load_contracts():
        for clause in contract["clauses"]:
            source = source_of(contract, clause["clause_id"])
            records = [results.get(result_key(source, model, BATCH_PROMPT_VERSION, config)) for config in configs]
            if None not in records:
                rows.append((source, clause["risk_label"], [r["risk"] for r in records]))
    return rows


def print_vote_comparison(rows, sizes):
    """Expected accuracy and stability of one analysis compared with majority votes."""
    print("\nMajority vote (simulated from the saved runs):")
    print(f"  {'Analyses per clause':<22} {'Expected correct':>18} {'Stability':>10} {'Calls':>6}")
    for size in [1, *sizes]:
        correct = scored = 0.0
        stabilities = []
        for _, gold, labels in rows:
            answers = answers_with_vote(labels, size)
            stabilities.append(stability(answers))
            accepted = ACCEPTED_RISKS.get(gold)
            if accepted is not None:
                scored += 1
                correct += sum(a in accepted for a in answers) / len(answers)
        name = "1 (today)" if size == 1 else f"vote of {size}"
        print(f"  {name:<22} {correct:>12.1f} / {scored:.0f} {sum(stabilities) / len(stabilities):>9.1%} "
              f"{size:>5}x")


def main():
    parser = argparse.ArgumentParser(description="Compare repeated runs of the contract evaluation.")
    parser.add_argument(
        "--configs", nargs="+", default=["low", "low-run2", "low-run3"],
        help="settings names of the saved runs to compare (as eval_contracts prints them)",
    )
    parser.add_argument("--vote", type=int, nargs="*", default=[], help="vote sizes to simulate, e.g. 3 5")
    args = parser.parse_args()

    rows = load_labels(args.configs)
    counts = Counter()
    changes = []
    for source, gold, labels in rows:
        kind = classify_labels(labels)
        counts[kind] += 1
        if kind != "stable":
            changes.append((kind, source, gold, labels))

    total = sum(counts.values())
    print(f"Model: {gemini_client.TEXT_MODEL} | Batch prompt version: {BATCH_PROMPT_VERSION} | "
          f"Runs: {len(args.configs)} ({', '.join(args.configs)})\n")
    for kind, name in KINDS.items():
        print(f"  {name:<38} {counts[kind]:>3} / {total}")
    if changes:
        print("\nClauses whose label changed (how many runs gave each label):")
        for kind, source, gold, labels in sorted(changes):
            spread = ", ".join(f"{label} {n}" for label, n in Counter(labels).most_common())
            print(f"  [{kind}] {source}: label {gold} -> {spread}")
    if args.vote:
        print_vote_comparison(rows, args.vote)


if __name__ == "__main__":
    main()