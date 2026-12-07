"""
Runs the whole template contract through the batch analysis as one contract text
and compares the results with the risk labels.

Usage (from the backend folder):
  python -m experiments.eval_batch_analysis
  python -m experiments.eval_batch_analysis --model gemini-3.6-flash --prompt-version 4
The second form shows older saved results without calling the API.
"""
import argparse

from app.analysis import BATCH_PROMPT_VERSION
from app.contract import analyze_contract
from app.gemini_client import TEXT_MODEL
from app.retrieval import LawRetriever
from experiments.common import TEMPLATE_SET_PATH, Scoreboard, load_json, load_results, result_key, save_results


def build_contract_text(test_cases):
    """Builds a numbered contract text, like a real contract, from the test set clauses."""
    lines = []
    previous_section = None
    for case in test_cases:
        section, number = case["source"].split()  # "Genel 13" -> ("Genel", "13")
        if section != previous_section:
            lines.append(f"\n{section.upper()} KOŞULLAR")
            previous_section = section
        lines.append(f"{number}- {case['text']}")
    return "\n".join(lines)


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate batch (whole-contract) analysis.")
    parser.add_argument("--model", default=TEXT_MODEL, help="model whose results to show")
    parser.add_argument("--prompt-version", type=int, default=BATCH_PROMPT_VERSION)
    return parser.parse_args()


def main():
    args = parse_args()
    read_only = args.model != TEXT_MODEL or args.prompt_version != BATCH_PROMPT_VERSION
    print(f"Model: {args.model} | Batch prompt version: {args.prompt_version}"
          f"{' | read-only (saved results)' if read_only else ''}")

    test_cases = load_json(TEMPLATE_SET_PATH)
    results = load_results()

    def key(source):
        return result_key(source, args.model, args.prompt_version)

    if not read_only and any(key(c["source"]) not in results for c in test_cases):
        print("Preparing retrieval...")
        retriever = LawRetriever()
        print("Analyzing contract...")
        analyzed, model_version = analyze_contract(build_contract_text(test_cases), retriever)
        print(f"Contract split into {len(analyzed)} clauses (test set has {len(test_cases)}).\n")

        labels = {c["source"]: c["risk_label"] for c in test_cases}
        for item in analyzed:
            results[key(item["clause_id"])] = {
                "source": item["clause_id"],
                "label": labels.get(item["clause_id"], "?"),
                "model": args.model,
                "model_version": model_version,
                "prompt_version": args.prompt_version,
                **item["analysis"].model_dump(),
            }
        save_results(results)

    scoreboard = Scoreboard()
    for case in test_cases:
        record = results.get(key(case["source"]))
        if record is None:
            print(f"? {case['source']}: no result\n")
            continue
        mark = scoreboard.score(case["risk_label"], record["risk"])
        print(f"{mark} {case['source']:<9} label: {case['risk_label']:<12} "
              f"model: {record['risk']:<12} articles: {record['cited_articles']}")
        print(f"     {record['explanation']}\n")

    scoreboard.print_summary()


if __name__ == "__main__":
    main()
