"""
Runs the single-clause analysis on the template contract test set and compares it with the risk labels.
Each result is saved immediately; on a re-run, clauses already evaluated with the same
model and prompt version are read from the saved results.

Usage (from the backend folder):
  python -m experiments.eval_clause_analysis
  python -m experiments.eval_clause_analysis --model gemini-3.5-flash-lite --prompt-version 2
The second form shows older saved results without calling the API.
"""
import argparse

from app.analysis import PROMPT_VERSION, analyze_clause
from app.gemini_client import TEXT_MODEL
from app.retrieval import LawRetriever
from experiments.common import TEMPLATE_SET_PATH, RESULTS_PATH, Scoreboard, load_json, load_results, result_key, save_results


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate single-clause analysis.")
    parser.add_argument("--model", default=TEXT_MODEL, help="model whose results to show")
    parser.add_argument("--prompt-version", type=int, default=PROMPT_VERSION)
    return parser.parse_args()


def main():
    args = parse_args()
    # New analyses can only be produced with the current model and prompt; anything else is read-only.
    read_only = args.model != TEXT_MODEL or args.prompt_version != PROMPT_VERSION
    print(f"Model: {args.model} | Prompt version: {args.prompt_version}"
          f"{' | read-only (saved results)' if read_only else ''}")

    test_cases = load_json(TEMPLATE_SET_PATH)
    results = load_results()
    retriever = None  # Only prepare retrieval if it is actually needed.
    scoreboard = Scoreboard()

    for i, case in enumerate(test_cases, start=1):
        key = result_key(case["source"], args.model, args.prompt_version)
        cached = key in results

        if not cached:
            if read_only:
                print(f"[{i}/{len(test_cases)}] ? {case['source']}: no saved result\n")
                continue
            if retriever is None:
                print("Preparing retrieval...\n")
                retriever = LawRetriever()
            analysis, model_version = analyze_clause(case["text"], retriever.search(case["text"]))
            results[key] = {
                "source": case["source"],
                "label": case["risk_label"],
                "model": args.model,
                "model_version": model_version,
                "prompt_version": args.prompt_version,
                **analysis.model_dump(),
            }
            # Save after every clause so a quota error never loses earlier work.
            save_results(results)

        record = results[key]
        mark = scoreboard.score(case["risk_label"], record["risk"])
        note = " (saved)" if cached else ""
        print(f"[{i}/{len(test_cases)}] {mark} {case['source']:<9} label: {case['risk_label']:<12} "
              f"model: {record['risk']:<12} articles: {record['cited_articles']}{note}")
        print(f"     {record['explanation']}\n")

    scoreboard.print_summary()
    print(f"All answers, including suggestions: {RESULTS_PATH}")


if __name__ == "__main__":
    main()
