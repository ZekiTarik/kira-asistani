"""
Shared paths and helpers for the experiment scripts.
"""
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
EVAL_DIR = DATA_DIR / "eval"

ARTICLES_PATH = DATA_DIR / "tbk_rental_articles.json"
SYNTHETIC_SET_PATH = EVAL_DIR / "retrieval_synthetic.json"   # short, everyday-language sentences
TEMPLATE_SET_PATH = EVAL_DIR / "template_contract.json"      # clauses of a real template contract
CONTRACTS_PATH = EVAL_DIR / "contracts.json"                 # whole labelled contracts in different formats
RESULTS_PATH = EVAL_DIR / "analysis_results.json"            # raw LLM analysis results


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------- Retrieval evaluation ----------

def chunk_articles(articles, method):
    """
    Splits articles into searchable chunks.
      "article"   -> one chunk per article
      "paragraph" -> one chunk per paragraph (paragraphs are separated by newlines)
    """
    chunks = []
    for article in articles:
        heading = " > ".join(article["heading_path"])
        texts = [article["text"]] if method == "article" else article["text"].split("\n")
        for text in texts:
            chunks.append({"article_no": article["article_no"], "heading": heading, "text": text})
    return chunks


def top_k_articles(scores, chunks, k=5):
    """Ranks articles from chunk scores: an article scores as its best chunk."""
    article_scores = {}
    for chunk, score in zip(chunks, scores):
        no = chunk["article_no"]
        article_scores[no] = max(score, article_scores.get(no, -1.0))
    return sorted(article_scores, key=article_scores.get, reverse=True)[:k]


def retrieval_hits(similarity, chunks, test_cases):
    """
    similarity: (number of test cases x number of chunks) score matrix.
    Returns (hit@1, hit@5, misses). A hit means one of the expected articles was found.
    """
    hit_1 = hit_5 = 0
    misses = []
    for i, case in enumerate(test_cases):
        top_5 = top_k_articles(similarity[i], chunks)
        if top_5[0] in case["expected_articles"]:
            hit_1 += 1
        if any(no in case["expected_articles"] for no in top_5):
            hit_5 += 1
        else:
            label = case.get("source") or case["text"][:50]
            misses.append((label, case["expected_articles"], top_5))
    return hit_1, hit_5, misses


# ---------- Analysis evaluation ----------

# Which model answers count as correct for each test label.
# Clauses labelled "ambiguous" are not scored, only reviewed.
ACCEPTED_RISKS = {
    "risky": {"red", "yellow"},
    "compliant": {"green"},
    "out_of_scope": {"out_of_scope"},
}

CATEGORY_NAMES = {
    "risky": "Risk detection (risky -> red/yellow)",
    "compliant": "No false alarm (compliant -> green)",
    "out_of_scope": "Out-of-scope recognition",
}


def result_key(source, model, prompt_version, config=""):
    """
    Identifies one saved answer. config names non-default experiment settings
    (for example "b5-p6-low"); results with the default settings have config "".
    """
    return (source, model, prompt_version, config)


def load_results():
    """Returns all saved analysis results as {result_key(...): record}."""
    if not RESULTS_PATH.exists():
        return {}
    return {
        result_key(r["source"], r["model"], r["prompt_version"], r.get("config", "")): r
        for r in load_json(RESULTS_PATH)
    }

def save_results(results):
    RESULTS_PATH.write_text(
        json.dumps(list(results.values()), ensure_ascii=False, indent=2), encoding="utf-8"
    )


class Scoreboard:
    """Counts correct answers per label category and prints the summary."""

    def __init__(self):
        self.counts = {label: [0, 0] for label in ACCEPTED_RISKS}  # [correct, total]
        # Clauses that cite at least one of their expected articles: [cites one, clauses with expected articles].
        # A right label for the wrong legal reason misleads the user too (Experiment 13).
        self.grounding = [0, 0]

    def score(self, label, risk, expected_articles=None, cited=None):
        """Records one answer and returns the mark to print: ✓, ✗ or – (not scored)."""
        accepted = ACCEPTED_RISKS.get(label)
        if accepted is None:
            return "–"
        self.counts[label][1] += 1
        if expected_articles:
            self.grounding[1] += 1
            if set(cited or []) & set(expected_articles):
                self.grounding[0] += 1
        if risk in accepted:
            self.counts[label][0] += 1
            return "✓"
        return "✗"

    def print_summary(self):
        print("Results:")
        total_correct = total = 0
        for label, (correct, count) in self.counts.items():
            print(f"  {CATEGORY_NAMES[label]:<42} {correct}/{count}")
            total_correct += correct
            total += count
        print(f"  {'Overall':<42} {total_correct}/{total}  (ambiguous clauses excluded)")
        grounded, with_articles = self.grounding
        if with_articles:
            print(f"  {'Cites an expected article':<42} {grounded}/{with_articles}")
