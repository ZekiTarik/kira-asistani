"""
Saves the vectors of the TBK article paragraphs next to the articles, so the server needs no
embedding call at startup. Run again whenever data/tbk_rental_articles.json changes.
Usage (from the backend folder):  python -m scripts.build_article_vectors
"""
from app.retrieval import ARTICLE_VECTORS_PATH, save_article_vectors

if __name__ == "__main__":
    count = save_article_vectors()
    print(f"{count} paragraph vectors saved to {ARTICLE_VECTORS_PATH.name}")