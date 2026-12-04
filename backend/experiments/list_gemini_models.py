"""
Tests the Gemini API connection and lists the models available with your API key.
Usage (from the backend folder):  python -m experiments.list_gemini_models
"""
import os

from app.gemini_client import client


def main():
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY not found. Check backend/.env.")

    text_models = []
    embedding_models = []
    for model in client.models.list():
        # Each model reports what it can do: generate text, create embeddings, etc.
        actions = getattr(model, "supported_actions", None) or []
        if "generateContent" in actions:
            text_models.append(model.name)
        if "embedContent" in actions:
            embedding_models.append(model.name)

    print("Connection OK.\n")
    print(f"Text generation models ({len(text_models)}):")
    for name in text_models:
        print("  ", name)
    print(f"\nEmbedding models ({len(embedding_models)}):")
    for name in embedding_models:
        print("  ", name)


if __name__ == "__main__":
    main()
