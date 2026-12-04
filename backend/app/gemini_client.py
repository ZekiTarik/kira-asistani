"""
Gemini API client and shared helpers.
The retrieval and analysis modules use the client defined here.
"""
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Model names are read from .env so they can be changed without touching the code.
# "gemini-3.5-flash" was routed to gemini-3.6-flash in quota logs, so the version is pinned explicitly.
TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.6-flash")
EMBEDDING_MODEL = "gemini-embedding-2"

# Transient errors: rate limit (429) and temporary server overload (503).
TRANSIENT_ERRORS = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")


def call_with_retry(operation, max_attempts=5):
    """
    Runs the given operation and retries with a growing delay on transient errors.
    Usage: call_with_retry(lambda: client.models.generate_content(...))
    """
    last_error = None
    for attempt in range(max_attempts):
        try:
            return operation()
        except Exception as error:
            if "PerDay" in str(error):
                # The daily quota is exhausted; waiting will not help, so stop right away.
                raise RuntimeError(
                    "Daily free-tier quota exhausted; it resets the next day. "
                    "Saved results are kept, so the script can be re-run later."
                ) from error
            if any(code in str(error) for code in TRANSIENT_ERRORS):
                last_error = error
                delay = 30 * (attempt + 1)
                # Show the start of the error so we can tell a 429 (rate limit) from a 503 (overload).
                print(f"   Transient API error ({str(error)[:70]}), retrying in {delay} s...")
                time.sleep(delay)
            else:
                raise
    raise RuntimeError(
        f"API did not respond after {max_attempts} attempts. Last error: {last_error}"
    ) from last_error
