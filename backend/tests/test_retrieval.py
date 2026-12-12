import json
from types import SimpleNamespace

import app.retrieval as retrieval


def fake_embed_via_api(texts, quick=False):
    return [[1.0, 0.0, 0.0] for _ in texts]


def test_user_queries_are_not_written_to_cache(monkeypatch, tmp_path):
    # Privacy: when save_to_cache=False, a user's text must never reach the disk.
    cache_path = tmp_path / "cache.json"
    cache_path.write_text(json.dumps({}), encoding="utf-8")
    monkeypatch.setattr(retrieval, "CACHE_PATH", cache_path)
    monkeypatch.setattr(retrieval, "_embed_via_api", fake_embed_via_api)

    retrieval.embed(["Kiraya veren Ahmet Yılmaz..."], "query", save_to_cache=False)

    assert json.loads(cache_path.read_text(encoding="utf-8")) == {}


def test_documents_are_cached(monkeypatch, tmp_path):
    cache_path = tmp_path / "cache.json"
    monkeypatch.setattr(retrieval, "CACHE_PATH", cache_path)
    monkeypatch.setattr(retrieval, "_embed_via_api", fake_embed_via_api)

    vectors = retrieval.embed(["madde metni"], "document")

    assert "document|madde metni" in json.loads(cache_path.read_text(encoding="utf-8"))
    assert abs((vectors[0] ** 2).sum() - 1.0) < 1e-9  # vectors are unit length




def test_embedding_request_uses_only_api_arguments(monkeypatch):
    # The fake has the same keyword-only arguments as the real SDK method, so a retry setting
    # passed to the API call by mistake (instead of to call_with_retry) fails here, not in production.
    def fake_embed_content(*, model, contents, config):
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0, 0.0]) for _ in contents])

    monkeypatch.setattr(retrieval.client.models, "embed_content", fake_embed_content)

    assert retrieval._embed_via_api(["a", "b"], quick=True) == [[1.0, 0.0], [1.0, 0.0]]



def test_retriever_starts_from_shipped_vectors_without_api(monkeypatch, tmp_path):
    # On a server the cache is empty: the article vectors must come from the shipped file.
    monkeypatch.setattr(retrieval, "CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(retrieval, "ARTICLE_VECTORS_PATH", tmp_path / "vectors.json")
    monkeypatch.setattr(retrieval, "_embed_via_api", fake_embed_via_api)
    count = retrieval.save_article_vectors()

    (tmp_path / "cache.json").unlink()

    def no_api(texts, quick=False):
        raise AssertionError("the API must not be called at startup")

    monkeypatch.setattr(retrieval, "_embed_via_api", no_api)
    assert len(retrieval.LawRetriever().chunk_vectors) == count


def test_retriever_recomputes_vectors_when_articles_changed(monkeypatch, tmp_path):
    # A stale file (an article text changed) must not silently give wrong vectors.
    vectors_path = tmp_path / "vectors.json"
    vectors_path.write_text(json.dumps({"title: eski | text: eski metin": [1.0, 0.0, 0.0]}), encoding="utf-8")
    monkeypatch.setattr(retrieval, "CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(retrieval, "ARTICLE_VECTORS_PATH", vectors_path)
    calls = []

    def counting_embed(texts, quick=False):
        calls.append(len(texts))
        return fake_embed_via_api(texts)

    monkeypatch.setattr(retrieval, "_embed_via_api", counting_embed)
    retrieval.LawRetriever()
    assert calls


def test_shipped_vectors_cover_all_articles():
    # Fails if tbk_rental_articles.json changed without running: python -m scripts.build_article_vectors
    articles = json.loads(retrieval.ARTICLES_PATH.read_text(encoding="utf-8"))
    texts = [c["text"] for c in retrieval.article_chunks(articles)]
    assert retrieval.load_article_vectors(texts) is not None