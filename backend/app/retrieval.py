"""
Semantic search over the rental provisions of the Turkish Code of Obligations (TBK).
Configuration chosen from the measurements in EXPERIMENTS.md:
gemini-embedding-2, paragraph-level chunks, 768 dimensions.
"""
import json

import numpy as np
from google.genai import types

from app.gemini_client import BACKEND_DIR, EMBEDDING_MODEL, call_with_retry, client

ARTICLES_PATH = BACKEND_DIR / "data" / "tbk_rental_articles.json"
EMBEDDING_DIM = 768
EMBED_BATCH_SIZE = 20
CACHE_PATH = BACKEND_DIR / "data" / "cache" / f"{EMBEDDING_MODEL}_{EMBEDDING_DIM}.json"
# Vectors of the article paragraphs, shipped with the code so a server starts without any API call.
# Rebuild after tbk_rental_articles.json changes:  python -m scripts.build_article_vectors
ARTICLE_VECTORS_PATH = BACKEND_DIR / "data" / f"tbk_article_vectors_{EMBEDDING_MODEL}_{EMBEDDING_DIM}.json"


def _embed_via_api(texts, quick=False):
    # gemini-embedding-2: each text must be its own Content, otherwise one combined vector is returned.
    contents = [types.Content(parts=[types.Part(text=t)]) for t in texts]
    max_attempts, base_delay = (2, 3) if quick else (5, 30)
    response = call_with_retry(
        lambda: client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=contents,
            config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
        ),
        max_attempts=max_attempts,
        base_delay=base_delay,
        retry_timeouts=not quick,
    )
    return [e.values for e in response.embeddings]


def embed(texts, role, *, quick=False, save_to_cache=True):
    """
    Converts texts to unit-length vectors. Previously computed vectors are read from the cache.
    role: "query" or "document" (the same text can have different vectors in each role).
    quick: short retries (for web requests).
    save_to_cache: False for user contracts, so their text is never written to disk.
    """
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}

    def key(text):
        return f"{role}|{text}"

    missing = list(dict.fromkeys(t for t in texts if key(t) not in cache))
    for i in range(0, len(missing), EMBED_BATCH_SIZE):
        batch = missing[i : i + EMBED_BATCH_SIZE]
        for text, vector in zip(batch, _embed_via_api(batch, quick)):
            cache[key(text)] = vector
        if save_to_cache:
            # Save after every batch so progress survives an interruption.
            CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")

    return _unit_length(np.array([cache[key(t)] for t in texts]))


def _unit_length(matrix):
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def document_text(heading, content):
    """Document format recommended for gemini-embedding-2."""
    return f"title: {heading} | text: {content}"


def query_text(sentence):
    """Query format recommended for gemini-embedding-2."""
    return f"task: search result | query: {sentence}"


def article_chunks(articles):
    """Splits the articles into paragraphs: each paragraph is searched on its own."""
    chunks = []
    for article in articles:
        heading = " > ".join(article["heading_path"])
        for paragraph in article["text"].split("\n"):
            chunks.append({"article_no": article["article_no"], "text": document_text(heading, paragraph)})
    return chunks


def save_article_vectors():
    """Computes the vectors of all article paragraphs and saves them to ARTICLE_VECTORS_PATH."""
    articles = json.loads(ARTICLES_PATH.read_text(encoding="utf-8"))
    texts = [c["text"] for c in article_chunks(articles)]
    vectors = embed(texts, "document")
    ARTICLE_VECTORS_PATH.write_text(json.dumps(dict(zip(texts, vectors.tolist()))), encoding="utf-8")
    return len(texts)


def load_article_vectors(texts):
    """Reads the shipped vectors; None if the file is missing or does not match the current texts."""
    if not ARTICLE_VECTORS_PATH.exists():
        return None
    stored = json.loads(ARTICLE_VECTORS_PATH.read_text(encoding="utf-8"))
    if any(t not in stored for t in texts):
        return None
    return _unit_length(np.array([stored[t] for t in texts]))


class LawRetriever:
    """Loads the articles once, prepares their vectors, then answers any number of searches."""

    def __init__(self):
        articles = json.loads(ARTICLES_PATH.read_text(encoding="utf-8"))
        self.articles = {a["article_no"]: a for a in articles}

        self.chunks = article_chunks(articles)
        texts = [c["text"] for c in self.chunks]
        vectors = load_article_vectors(texts)
        if vectors is None:
            # Missing or outdated file: compute the vectors with the API (slower, uses quota).
            vectors = embed(texts, "document")
        self.chunk_vectors = vectors

    def rank_articles(self, query_vector):
        """All article numbers, closest to a query vector first. An article scores as its best paragraph."""
        scores = self.chunk_vectors @ query_vector
        article_scores = {}
        for chunk, score in zip(self.chunks, scores):
            no = chunk["article_no"]
            article_scores[no] = max(score, article_scores.get(no, -1.0))
        return sorted(article_scores, key=article_scores.get, reverse=True)

    def _top_articles(self, query_vector, k):
        return [self.articles[no] for no in self.rank_articles(query_vector)[:k]]

    def search(self, sentence, k=5):
        """Returns the k articles closest to a single sentence."""
        return self.search_many([sentence], k)[0]

    def search_many(self, sentences, k=5, *, quick=False, save_to_cache=True):
        """Searches several sentences at once; their vectors are computed in one go."""
        query_vectors = embed(
            [query_text(s) for s in sentences], "query", quick=quick, save_to_cache=save_to_cache
        )
        return [self._top_articles(v, k) for v in query_vectors]