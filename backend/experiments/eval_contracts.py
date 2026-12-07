"""
Runs whole labelled contracts through the same pipeline the API uses (masking, splitting,
retrieval, batch analysis) and scores the answers per contract and overall.

Contracts: the real template contract (data/eval/template_contract.json) plus the contracts in
data/eval/contracts.json, which use other numbering styles and contain more risky clauses.

Usage (from the backend folder):
  python -m experiments.eval_contracts --split-only     # check clause splitting, no API call
  python -m experiments.eval_contracts                  # analyze (only clauses without saved results)
  python -m experiments.eval_contracts --model gemini-3.5-flash-lite --prompt-version 4
The last form shows older saved results without calling the API.
"""
import argparse
import time

from app.analysis import BATCH_PROMPT_VERSION
from app.contract import analyze_contract, split_into_clauses
from app.gemini_client import TEXT_MODEL
from app.masking import mask_personal_data
from experiments.common import (
    CONTRACTS_PATH, TEMPLATE_SET_PATH, Scoreboard, load_json, load_results, save_results,
)
from experiments.eval_batch_analysis import build_contract_text


def load_contracts():
    template = load_json(TEMPLATE_SET_PATH)
    contracts = [{
        "name": "template",
        "text": build_contract_text(template),
        "clauses": [
            {"clause_id": c["source"], "risk_label": c["risk_label"],
             "expected_articles": c["expected_articles"], "reason": ""}
            for c in template
        ],
    }]
    return contracts + load_json(CONTRACTS_PATH)


def source_of(contract, clause_id):
    # Template results were saved before this script existed, under the bare clause id.
    return clause_id if contract["name"] == "template" else f"{contract['name']}: {clause_id}"


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate whole labelled contracts.")
    parser.add_argument("--model", default=TEXT_MODEL, help="model whose results to show")
    parser.add_argument("--prompt-version", type=int, default=BATCH_PROMPT_VERSION)
    parser.add_argument("--split-only", action="store_true", help="only check clause splitting (no API call)")
    return parser.parse_args()


def check_splitting(contracts):
    ok = True
    for contract in contracts:
        got = [c["clause_id"] for c in split_into_clauses(mask_personal_data(contract["text"]))]
        expected = [c["clause_id"] for c in contract["clauses"]]
        status = "OK" if got == expected else "MISMATCH"
        ok &= got == expected
        print(f"{contract['name']:<14} {len(got):>3} clauses  {status}")
        if got != expected:
            print(f"   expected: {expected}\n   got:      {got}")
    return ok


def main():
    args = parse_args()
    contracts = load_contracts()
    if not check_splitting(contracts) or args.split_only:
        return

    read_only = args.model != TEXT_MODEL or args.prompt_version != BATCH_PROMPT_VERSION
    print(f"\nModel: {args.model} | Batch prompt version: {args.prompt_version}"
          f"{' | read-only (saved results)' if read_only else ''}\n")
    results = load_results()

    def key(contract, clause_id):
        return (source_of(contract, clause_id), args.model, args.prompt_version)

    retriever = None
    for contract in contracts:
        if read_only or all(key(contract, c["clause_id"]) in results for c in contract["clauses"]):
            continue
        if retriever is None:
            from app.retrieval import LawRetriever  # loaded only when an analysis is needed
            retriever = LawRetriever()
        print(f"Analyzing {contract['name']}...")
        started = time.perf_counter()
        analyzed, model_version = analyze_contract(contract["text"], retriever)
        seconds = round(time.perf_counter() - started, 1)
        print(f"   {len(analyzed)} clauses in {seconds} s ({model_version})")
        labels = {c["clause_id"]: c["risk_label"] for c in contract["clauses"]}
        for item in analyzed:
            results[key(contract, item["clause_id"])] = {
                "source": source_of(contract, item["clause_id"]),
                "label": labels.get(item["clause_id"], "?"),
                "model": args.model,
                "model_version": model_version,
                "prompt_version": args.prompt_version,
                "contract_seconds": seconds,
                **item["analysis"].model_dump(),
            }
        save_results(results)

    overall = Scoreboard()
    misses = []
    for contract in contracts:
        scoreboard = Scoreboard()
        for clause in contract["clauses"]:
            record = results.get(key(contract, clause["clause_id"]))
            if record is None:
                continue
            mark = scoreboard.score(clause["risk_label"], record["risk"])
            overall.score(clause["risk_label"], record["risk"])
            if mark == "✗":
                misses.append((contract["name"], clause, record))
        print(f"--- {contract['name']} ---")
        scoreboard.print_summary()
        print()

    print("=== All contracts ===")
    overall.print_summary()
    if misses:
        print("\nWrong answers:")
        for name, clause, record in misses:
            print(f"✗ {name} / {clause['clause_id']}: label {clause['risk_label']}, model {record['risk']} "
                  f"(expected articles {clause['expected_articles']}, cited {record['cited_articles']})")
            if clause.get("reason"):
                print(f"   label reason: {clause['reason']}")
            print(f"   model said:   {record['explanation']}\n")


if __name__ == "__main__":
    main()