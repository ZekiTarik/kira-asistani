"""
Compares Gemini embedding models and chunking methods on the retrieval test sets.
Vectors are cached in data/cache/; re-runs do not call the API again.
Usage (from the backend folder):  python -m experiments.compare_gemini_embeddings
"""
import json

import numpy as np
from google.genai import types

from app.gemini_client import call_with_retry, client
from experiments.common import (
    ARTICLES_PATH, DATA_DIR, SYNTHETIC_SET_PATH, TEMPLATE_SET_PATH,
    chunk_articles, load_json, retrieval_hits,
)

CACHE_DIR = DATA_DIR / "cache"
TEST_SETS = {"synthetic": SYNTHETIC_SET_PATH, "template": TEMPLATE_SET_PATH}
MODELS = ["gemini-embedding-001", "gemini-embedding-2"]
CHUNKING_METHODS = ["article", "paragraph"]
EMBEDDING_DIM = 768
EMBED_BATCH_SIZE = 20


# ---------- Model-specific input formats ----------

def document_text(model, heading, content):
    if model == "gemini-embedding-2":
        return f"title: {heading} | text: {content}"
    return f"{heading}\n{content}"


def query_text(model, sentence):
    if model == "gemini-embedding-2":
        return f"task: search result | query: {sentence}"
    return sentence


# ---------- API call and cache ----------

def embed_via_api(model, texts, role):
    config = {"output_dimensionality": EMBEDDING_DIM}
    if model == "gemini-embedding-001":
        config["task_type"] = "RETRIEVAL_QUERY" if role == "query" else "RETRIEVAL_DOCUMENT"
        contents = texts
    else:
        # gemini-embedding-2: each text must be its own Content, otherwise one combined vector is returned.
        contents = [types.Content(parts=[types.Part(text=t)]) for t in texts]
    response = call_with_retry(lambda: client.models.embed_content(
        model=model, contents=contents, config=types.EmbedContentConfig(**config),
    ))
    return [e.values for e in response.embeddings]


def embed(model, texts, role):
    """Converts texts to unit-length vectors, reading previously computed ones from the cache."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{model}_{EMBEDDING_DIM}.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    def key(text):
        return f"{role}|{text}"  # The same text can have different query and document vectors.

    missing = list(dict.fromkeys(t for t in texts if key(t) not in cache))
    if missing:
        print(f"   Requesting {len(missing)} new vectors from the API ({role})...")
    for i in range(0, len(missing), EMBED_BATCH_SIZE):
        batch = missing[i : i + EMBED_BATCH_SIZE]
        for text, vector in zip(batch, embed_via_api(model, batch, role)):
            cache[key(text)] = vector
        cache_path.write_text(json.dumps(cache), encoding="utf-8")

    matrix = np.array([cache[key(t)] for t in texts])
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def evaluate(model, method, articles, test_cases):
    query_vectors = embed(model, [query_text(model, c["text"]) for c in test_cases], "query")
    chunks = chunk_articles(articles, method)
    chunk_vectors = embed(model, [document_text(model, c["heading"], c["text"]) for c in chunks], "document")
    return retrieval_hits(query_vectors @ chunk_vectors.T, chunks, test_cases)


def main():
    articles = load_json(ARTICLES_PATH)

    rows = []
    for set_name, path in TEST_SETS.items():
        all_cases = load_json(path)
        # Clauses with no matching article (expected_articles: []) are not part of this measurement.
        test_cases = [c for c in all_cases if c["expected_articles"]]
        n = len(test_cases)
        print(f"\n##### {set_name}: {n} sentences ({len(all_cases) - n} without a matching article excluded) #####")

        for model in MODELS:
            for method in CHUNKING_METHODS:
                hit_1, hit_5, misses = evaluate(model, method, articles, test_cases)
                print(f"{model} | {method}:  Hit@1: {hit_1}/{n}   Hit@5: {hit_5}/{n}")
                for label, expected, found in misses:
                    print(f"   ✗ {label}  expected: {expected}  found: {found}")
                rows.append((set_name, model, method, hit_1, hit_5, n))

    print("\n" + "=" * 72)
    print(f"{'Test set':<11}{'Model':<24}{'Chunking':<11}{'Hit@1':>12}{'Hit@5':>12}")
    for set_name, model, method, hit_1, hit_5, n in rows:
        print(f"{set_name:<11}{model:<24}{method:<11}{f'{hit_1}/{n}':>12}{f'{hit_5}/{n}':>12}")


if __name__ == "__main__":
    main()
