"""
Shared test setup.
Tests never call the real Gemini API: LLM and embedding calls are replaced with fakes,
so they run offline, cost no quota and give the same result every time.
"""
import os

# Set a dummy key before the app is imported. load_dotenv() does not override existing
# variables, so the real key in .env is never used during tests.
os.environ["GEMINI_API_KEY"] = "test-key"