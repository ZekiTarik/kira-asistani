"""
Gemini API client and shared helpers.
The retrieval and analysis modules use the client defined here.
"""
import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# Without a timeout, a request that Google never answers keeps waiting forever and blocks
# the server thread that runs it. With it, the request fails and the retry/fallback logic takes over.
REQUEST_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "60"))

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_SECONDS * 1000),  # milliseconds
)

# Model names are read from .env so they can be changed without touching the code.
# "gemini-3.5-flash" was routed to gemini-3.6-flash in quota logs, so the version is pinned explicitly.
TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.6-flash")
# Used by the API when the main model is overloaded or out of quota. flash-lite was measured
# in EXPERIMENTS.md (Experiment 4) and has its own quota. Set to an empty value to disable.
FALLBACK_TEXT_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = "gemini-embedding-2"

logger = logging.getLogger("kira_asistani.gemini")

# How much the text model "thinks" before answering: minimal, low, medium or high; empty means the
# model's own default (medium for gemini-3.6-flash). "low" kept every risky clause in two evaluation
# runs and gave the same overall score as medium, with less thinking time (EXPERIMENTS.md, Experiment 7).
THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "low")



def optional_number(value, kind):
    """An optional number setting from the environment: None if it is missing or empty."""
    return kind(value) if value not in (None, "") else None


# Sampling. Temperature 0 and a fixed seed made repeated analyses agree more often with no loss of
# accuracy (EXPERIMENTS.md, Experiment 12). An empty value restores the model's own default
# (temperature 1.0 for Gemini 3, which Google recommends in general).
TEMPERATURE = optional_number(os.getenv("GEMINI_TEMPERATURE", "0"), float)
SEED = optional_number(os.getenv("GEMINI_SEED", "42"), int)


# Transient errors: rate limit (429) and temporary server overload (503).
TRANSIENT_ERRORS = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")


class AIServiceUnavailable(Exception):
    """Raised when no model could answer (overload, quota, timeout, repeated transient errors)."""


def is_timeout(error):
    """
    True for a request that ran out of time. Two forms:
    - our side gave up: the SDK raises its own copy of httpx's TimeoutException
      (ReadTimeout, ConnectTimeout, ...), so it is recognized by class name;
    - Google gave up: the SDK sends our timeout to the server as a deadline, and the server
      answers "504 DEADLINE_EXCEEDED" when the model could not finish in time.
    """
    if isinstance(error, TimeoutError) or "DEADLINE_EXCEEDED" in str(error):
        return True
    return any(cls.__name__ == "TimeoutException" for cls in type(error).__mro__)

def call_with_retry(operation, max_attempts=5, base_delay=30, retry_timeouts=True):
    """
    Runs the given operation and retries with a growing delay on transient errors.
    Usage: call_with_retry(lambda: client.models.generate_content(...))
    Experiments use the patient defaults; the API passes short values so users are not kept waiting.
    retry_timeouts=False: a timed-out request is not repeated on the same model (the API uses this:
    a model that did not answer in time rarely answers on the next try, and the user is waiting).
    """
    last_error = None
    for attempt in range(max_attempts):
        try:
            return operation()
        except Exception as error:
            if "PerDay" in str(error):
                # The daily quota is exhausted; waiting will not help, so stop right away.
                raise AIServiceUnavailable(
                    "Daily free-tier quota exhausted; it resets the next day. "
                    "Saved results are kept, so the script can be re-run later."
                ) from error
            if is_timeout(error) and not retry_timeouts:
                raise AIServiceUnavailable(f"No answer within {REQUEST_TIMEOUT_SECONDS} s.") from error
            if is_timeout(error) or any(code in str(error) for code in TRANSIENT_ERRORS):
                last_error = error
                if attempt + 1 < max_attempts:
                    delay = base_delay * (attempt + 1)
                    # Show the start of the error so we can tell a 429 (rate limit) from a 503 (overload).
                    print(f"   Transient API error ({str(error)[:70]}), retrying in {delay} s...")
                    time.sleep(delay)
            else:
                raise
    raise AIServiceUnavailable(
        f"API did not respond after {max_attempts} attempts. Last error: {last_error}"
    ) from last_error


def generate_json(prompt, system_prompt, schema, *, quick=False, use_fallback=False):
    """
    Asks the text model for a JSON answer that matches the given pydantic schema.
    quick=True        -> short retries (for web requests).
    use_fallback=True -> if the main model fails, try FALLBACK_TEXT_MODEL.
    Returns the raw response; response.model_version tells which model actually answered.
    """
    models = [TEXT_MODEL]
    if use_fallback and FALLBACK_TEXT_MODEL and FALLBACK_TEXT_MODEL != TEXT_MODEL:
        models.append(FALLBACK_TEXT_MODEL)
    max_attempts, base_delay = (2, 3) if quick else (5, 30)

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        response_mime_type="application/json",
        response_schema=schema,
        thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL) if THINKING_LEVEL else None,
        temperature=TEMPERATURE,
        seed=SEED,
    )
    last_error = None
    for model in models:
        try:
            response = call_with_retry(
                lambda: client.models.generate_content(model=model, contents=prompt, config=config),
                max_attempts=max_attempts,
                base_delay=base_delay,
                retry_timeouts=not quick,
            )
            _log_usage(model, response)
            return response
        except AIServiceUnavailable as error:
            last_error = error
            print(f"   {model} unavailable, trying the next model if any...")
    raise last_error




def _log_usage(model, response):
    """Logs the tokens of one request: the basis of its cost (thinking tokens are billed as output)."""
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return
    thinking = usage.thoughts_token_count or 0
    output = (usage.candidates_token_count or 0) + thinking
    logger.info(
        "%s: %d input, %d output tokens (%d thinking)", model, usage.prompt_token_count or 0, output, thinking
    )