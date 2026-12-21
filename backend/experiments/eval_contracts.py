"""
Runs whole labelled contracts through the same pipeline the API uses (masking, splitting,
retrieval, batch analysis) and scores the answers per contract and overall.

Contracts: the real template contract (data/eval/template_contract.json) plus the contracts in
data/eval/contracts.json, which use other numbering styles and contain more risky clauses.

Usage (from the backend folder):
  python -m experiments.eval_contracts --split-only       # check clause splitting, no API call
  python -m experiments.eval_contracts                    # default settings (analyzes only unsaved clauses)
  python -m experiments.eval_contracts --thinking low     # experiment settings, saved separately
  python -m experiments.eval_contracts --batch-size 5 --parallel 6
  python -m experiments.eval_contracts --model gemini-3.5-flash-lite
  python -m experiments.eval_contracts --thinking low --show-only   
  python -m experiments.eval_contracts --run 2            # a repeat of the default run, saved separately # 
  python -m experiments.eval_contracts --temperature 0 --seed 42 --run 2   # Experiment 12
  saved results, no API call
"""
import argparse
import logging
import time

import app.contract as contract_module
import app.gemini_client as gemini_client
from app.analysis import BATCH_PROMPT_VERSION
from app.contract import analyze_contract, split_into_clauses
from app.masking import mask_personal_data
from experiments.common import (
    CONTRACTS_PATH, TEMPLATE_SET_PATH, Scoreboard, load_json, load_results, result_key, save_results,
)
from experiments.eval_batch_analysis import build_contract_text

DEFAULT_BATCH_SIZE = contract_module.BATCH_SIZE
DEFAULT_PARALLEL = contract_module.MAX_PARALLEL_BATCHES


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
    parser.add_argument("--model", default=gemini_client.TEXT_MODEL, help="text model to run or show")
    parser.add_argument("--prompt-version", type=int, default=BATCH_PROMPT_VERSION)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE, help="clauses per request")
    parser.add_argument("--parallel", type=int, default=DEFAULT_PARALLEL, help="requests sent at the same time")
    parser.add_argument(
        "--thinking", default=gemini_client.THINKING_LEVEL,
        help='minimal, low, medium or high; "" for the model default (the API setting if omitted)',
    )
    parser.add_argument("--temperature", type=float, default=gemini_client.TEMPERATURE,
    help="sampling temperature (Experiment 12); the model default if omitted")
    parser.add_argument("--seed", type=int, default=gemini_client.SEED, help="fixed sampling seed (Experiment 12)")
    parser.add_argument("--candidates", type=int, default=contract_module.CANDIDATE_ARTICLES,
                        help="TBK articles retrieved per clause (Experiment 15)")
    parser.add_argument("--run", type=int, default=1, help="repeat number, to measure consistency (Experiment 10)")
    parser.add_argument("--show-only", action="store_true", help="show saved results without calling the API")
    parser.add_argument("--split-only", action="store_true", help="only check clause splitting (no API call)")
    return parser.parse_args()


def config_name(args):
    """Short name of the non-default settings, e.g. "b5-p6-low"; "" for the defaults."""
    parts = []
    if args.batch_size != DEFAULT_BATCH_SIZE:
        parts.append(f"b{args.batch_size}")
    if args.parallel != DEFAULT_PARALLEL:
        parts.append(f"p{args.parallel}")
    if args.thinking:
        parts.append(args.thinking)
    if args.temperature is not None:
        parts.append(f"t{args.temperature:g}")
    if args.seed is not None:
        parts.append(f"s{args.seed}")
    if args.candidates != 5:  # every result before Experiment 15 used 5 candidate articles
        parts.append(f"k{args.candidates}")
    if args.run > 1:
        parts.append(f"run{args.run}")
    return "-".join(parts)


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
    # Show the project's log lines (batch timings, token usage) while the script runs.
    project_logger = logging.getLogger("kira_asistani")
    project_logger.addHandler(logging.StreamHandler())
    project_logger.setLevel(logging.INFO)
    contracts = load_contracts()
    if not check_splitting(contracts) or args.split_only:
        return

    config = config_name(args)
    read_only = args.show_only or args.prompt_version != BATCH_PROMPT_VERSION
    print(f"\nModel: {args.model} | Batch prompt version: {args.prompt_version} | "
          f"Settings: {config or 'default'}{' | read-only (saved results)' if read_only else ''}\n")

    # Experiment settings are applied to the same modules the API uses.
    gemini_client.TEXT_MODEL = args.model
    gemini_client.THINKING_LEVEL = args.thinking
    gemini_client.TEMPERATURE = args.temperature
    gemini_client.SEED = args.seed
    contract_module.BATCH_SIZE = args.batch_size
    contract_module.MAX_PARALLEL_BATCHES = args.parallel
    contract_module.CANDIDATE_ARTICLES = args.candidates

    results = load_results()

    def key(contract, clause_id):
        return result_key(source_of(contract, clause_id), args.model, args.prompt_version, config)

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
                "config": config,
                "contract_seconds": seconds,
                **item["analysis"].model_dump(),
            }
        save_results(results)

    overall = Scoreboard()
    misses = []
    other_articles = []  # right label, but none of the expected articles cited
    for contract in contracts:
        scoreboard = Scoreboard()
        seconds = None
        for clause in contract["clauses"]:
            record = results.get(key(contract, clause["clause_id"]))
            if record is None:
                continue
            seconds = record.get("contract_seconds", seconds)
            articles = (clause["expected_articles"], record["cited_articles"])
            mark = scoreboard.score(clause["risk_label"], record["risk"], *articles)
            overall.score(clause["risk_label"], record["risk"], *articles)
            if mark == "✗":
                misses.append((contract["name"], clause, record))
            elif mark == "✓" and clause["expected_articles"] and not set(articles[0]) & set(articles[1]):
                other_articles.append((contract["name"], clause, record))
        timing = f"{seconds} s" if seconds is not None else "time not recorded"
        print(f"--- {contract['name']} ({len(contract['clauses'])} clauses, {timing}) ---")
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



    if other_articles:
        print("\nRight label, other articles:")
        for name, clause, record in other_articles:
            print(f"~ {name} / {clause['clause_id']}: expected {clause['expected_articles']}, "
                  f"cited {record['cited_articles']}")


if __name__ == "__main__":
    main()