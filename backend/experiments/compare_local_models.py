"""
Compares local (open-source) embedding models and chunking methods on the synthetic test set.
Requires the dev dependencies:  pip install -r requirements-dev.txt
Usage (from the backend folder):  python -m experiments.compare_local_models
"""
import os
import time

# Silence the harmless Windows "symlinks" warning (must be set before the library is imported).
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from sentence_transformers import SentenceTransformer  # noqa: E402

from experiments.common import (  # noqa: E402
    ARTICLES_PATH, SYNTHETIC_SET_PATH, chunk_articles, load_json, retrieval_hits,
)

MODELS = [
    {"name": "intfloat/multilingual-e5-base", "query_prefix": "query: ", "document_prefix": "passage: "},
    {"name": "BAAI/bge-m3", "query_prefix": "", "document_prefix": ""},
]
CHUNKING_METHODS = ["article", "paragraph"]


def evaluate(model, model_info, chunks, test_cases):
    chunk_vectors = model.encode(
        [f"{model_info['document_prefix']}{c['heading']}\n{c['text']}" for c in chunks],
        normalize_embeddings=True,
    )
    query_vectors = model.encode(
        [model_info["query_prefix"] + c["text"] for c in test_cases],
        normalize_embeddings=True,
    )
    return retrieval_hits(query_vectors @ chunk_vectors.T, chunks, test_cases)


def main():
    articles = load_json(ARTICLES_PATH)
    test_cases = load_json(SYNTHETIC_SET_PATH)
    n = len(test_cases)
    print(f"{len(articles)} articles, {n} test sentences loaded.\n")

    rows = []
    for model_info in MODELS:
        model = SentenceTransformer(model_info["name"])  # Load once, use for both methods.
        for method in CHUNKING_METHODS:
            chunks = chunk_articles(articles, method)
            start = time.time()
            hit_1, hit_5, misses = evaluate(model, model_info, chunks, test_cases)
            elapsed = time.time() - start
            rows.append((model_info["name"], method, len(chunks), hit_1, hit_5, elapsed))

            print(f"=== {model_info['name']} | {method} ({len(chunks)} chunks) ===")
            print(f"Hit@1: {hit_1}/{n}   Hit@5: {hit_5}/{n}   ({elapsed:.1f} s)")
            for label, expected, found in misses:
                print(f"   ✗ {label}  expected: {expected}  found: {found}")
            print()

    print("=" * 84)
    print(f"{'Model':<32}{'Chunking':<11}{'Chunks':>7}{'Hit@1':>11}{'Hit@5':>11}{'Time':>10}")
    for name, method, chunk_count, hit_1, hit_5, elapsed in rows:
        print(f"{name:<32}{method:<11}{chunk_count:>7}{f'{hit_1}/{n}':>11}{f'{hit_5}/{n}':>11}{f'{elapsed:.1f} s':>10}")


if __name__ == "__main__":
    main()
