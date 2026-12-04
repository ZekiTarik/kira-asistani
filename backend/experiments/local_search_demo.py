"""
First semantic search demo with a small local embedding model.
Embeds the law articles and finds the closest articles for a few sample contract sentences.
Requires the dev dependencies:  pip install -r requirements-dev.txt
Usage (from the backend folder):  python -m experiments.local_search_demo
"""
from sentence_transformers import SentenceTransformer

from experiments.common import ARTICLES_PATH, load_json

MODEL_NAME = "intfloat/multilingual-e5-small"

# Sample clauses and tenant questions. None of them uses the exact wording of the law
# (e.g. "güvence", "gereksinim"), which is what makes the search hard.
SAMPLE_SENTENCES = [
    "Kiracıdan 6 aylık kira tutarında depozito alınacaktır.",
    "Ev sahibi kirayı her yıl yüzde 50 artırabilir.",
    "Kira geç ödenirse kiracı her gün için ceza öder.",
    "Kiracı evi başkasına kiraya veremez.",
    "Ev sahibi oğlu evleneceği için evi boşaltmamı istiyor.",
]


def article_text(article):
    heading = " > ".join(article["heading_path"])
    # e5 models expect documents to be prefixed with "passage: ".
    return f"passage: {heading}\n{article['text']}"


def main():
    articles = load_json(ARTICLES_PATH)
    print(f"{len(articles)} articles loaded. Loading model (downloaded on first run)...")
    model = SentenceTransformer(MODEL_NAME)

    # normalize_embeddings=True makes every vector unit length, so a dot product is cosine similarity.
    article_vectors = model.encode([article_text(a) for a in articles], normalize_embeddings=True)
    print(f"Each article became a vector of {article_vectors.shape[1]} numbers.\n")

    for sentence in SAMPLE_SENTENCES:
        # e5 models expect queries to be prefixed with "query: ".
        sentence_vector = model.encode(f"query: {sentence}", normalize_embeddings=True)
        similarities = article_vectors @ sentence_vector
        top_3 = similarities.argsort()[::-1][:3]

        print(f"SENTENCE: {sentence}")
        for idx in top_3:
            article = articles[idx]
            print(f"   {similarities[idx]:.3f}  ARTICLE {article['article_no']} — {' > '.join(article['heading_path'])}")
        print()


if __name__ == "__main__":
    main()
