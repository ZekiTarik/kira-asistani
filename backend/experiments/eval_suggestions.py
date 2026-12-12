"""
Scores the suggested wordings for the risky clauses of data/eval/contracts.json with the
conditions in their "suggestion_checks", for every saved setting. No API call: it reads the
results saved by experiments/eval_contracts.py.

Usage (from the backend folder):
  python -m experiments.eval_suggestions             # summary per setting
  python -m experiments.eval_suggestions --details   # also every failed suggestion
"""
import argparse
from collections import defaultdict

from experiments.common import CONTRACTS_PATH, load_json, load_results
from experiments.suggestions import check_suggestion


def main():
    parser = argparse.ArgumentParser(description="Score suggested wordings of risky clauses.")
    parser.add_argument("--details", action="store_true", help="print every failed suggestion")
    args = parser.parse_args()

    clauses = {
        f"{contract['name']}: {clause['clause_id']}": clause
        for contract in load_json(CONTRACTS_PATH)
        for clause in contract["clauses"]
        if clause["risk_label"] == "risky"
    }

    # Group the saved answers by setting: (model, prompt version, config).
    runs = defaultdict(dict)
    for (source, model, prompt_version, config), record in load_results().items():
        if source in clauses:
            runs[(model, prompt_version, config or "default")][source] = record

    print(f"{'Model':<24} {'Prompt':>6} {'Setting':<10} {'Flagged':>8} {'Suggestion':>11} {'Passes':>7}")
    for (model, prompt_version, config), records in sorted(runs.items()):
        flagged = [r for r in records.values() if r["risk"] in ("red", "yellow")]
        with_text = [r for r in flagged if r.get("suggestion")]
        failed = {s: check_suggestion(r.get("suggestion"), clauses[s]["suggestion_checks"])
                  for s, r in records.items() if r in with_text}
        passed = sum(1 for f in failed.values() if not f)
        print(f"{model:<24} {prompt_version:>6} {config:<10} {len(flagged):>5}/{len(records):<2} "
              f"{len(with_text):>8}    {passed:>4}/{len(with_text)}")
        if args.details:
            for source, problems in failed.items():
                if problems:
                    print(f"   ✗ {source}: {'; '.join(problems)}\n      {records[source]['suggestion']}")
            for source, record in records.items():
                if record in flagged and not record.get("suggestion"):
                    print(f"   – {source}: flagged {record['risk']} but no suggestion")
            print()


if __name__ == "__main__":
    main()