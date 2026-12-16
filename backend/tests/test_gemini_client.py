"""
Retry, timeout and fallback behaviour, tested with fake API calls (no network, no waiting).
"""

import logging
from types import SimpleNamespace

import pytest

import app.gemini_client as gemini_client
from app.gemini_client import AIServiceUnavailable, call_with_retry, generate_json


class TimeoutException(Exception):
    pass


class ReadTimeout(TimeoutException):
    """Imitates the SDK's timeout error, which is recognized by its TimeoutException base class."""


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda seconds: None)


def counting(*outcomes):
    """Returns an operation that raises or returns the given outcomes in order, and its call log."""
    calls = []

    def operation():
        outcome = outcomes[len(calls)]
        calls.append(outcome)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return operation, calls


def test_timeout_is_recognized():
    assert gemini_client.is_timeout(ReadTimeout("timed out"))
    assert gemini_client.is_timeout(TimeoutError())
        # Google's answer when the model could not finish before the deadline we sent.
    assert gemini_client.is_timeout(Exception("504 DEADLINE_EXCEEDED. {'error': {'code': 504}}"))
    assert not gemini_client.is_timeout(ValueError("timed out"))


def test_timeout_is_retried_by_default():
    operation, calls = counting(ReadTimeout("timed out"), "answer")
    assert call_with_retry(operation, max_attempts=2, base_delay=0) == "answer"
    assert len(calls) == 2


def test_timeout_is_not_retried_when_the_user_is_waiting():
    operation, calls = counting(ReadTimeout("timed out"), "answer")
    with pytest.raises(AIServiceUnavailable):
        call_with_retry(operation, max_attempts=2, base_delay=0, retry_timeouts=False)
    assert len(calls) == 1


def test_quick_request_moves_to_the_fallback_model_after_a_timeout(monkeypatch):
    asked = []

    def fake_generate_content(model, contents, config):
        asked.append(model)
        if model == gemini_client.TEXT_MODEL:
            raise ReadTimeout("timed out")
        return SimpleNamespace(model_version=model)

    monkeypatch.setattr(gemini_client.client.models, "generate_content", fake_generate_content)
    monkeypatch.setattr(gemini_client, "FALLBACK_TEXT_MODEL", "fallback-model")

    response = generate_json("prompt", "system", None, quick=True, use_fallback=True)

    assert asked == [gemini_client.TEXT_MODEL, "fallback-model"]  # main model asked only once
    assert response.model_version == "fallback-model"



def test_thinking_level_is_sent_only_when_set(monkeypatch):
    configs = []

    def fake_generate_content(model, contents, config):
        configs.append(config)
        return SimpleNamespace(model_version=model)

    monkeypatch.setattr(gemini_client.client.models, "generate_content", fake_generate_content)

    monkeypatch.setattr(gemini_client, "THINKING_LEVEL", "")
    generate_json("prompt", "system", None)
    monkeypatch.setattr(gemini_client, "THINKING_LEVEL", "low")
    generate_json("prompt", "system", None)

    assert configs[0].thinking_config is None  # empty setting: the model's own default
    assert configs[1].thinking_config.thinking_level.value.lower() == "low"



def test_temperature_and_seed_are_sent_only_when_set(monkeypatch):
    configs = []

    def fake_generate_content(model, contents, config):
        configs.append(config)
        return SimpleNamespace(model_version=model)

    monkeypatch.setattr(gemini_client.client.models, "generate_content", fake_generate_content)

    monkeypatch.setattr(gemini_client, "TEMPERATURE", None)
    monkeypatch.setattr(gemini_client, "SEED", None)
    generate_json("prompt", "system", None)
    monkeypatch.setattr(gemini_client, "TEMPERATURE", 0.0)
    monkeypatch.setattr(gemini_client, "SEED", 42)
    generate_json("prompt", "system", None)

    assert configs[0].temperature is None and configs[0].seed is None  # the model's defaults
    assert configs[1].temperature == 0.0 and configs[1].seed == 42


def test_optional_number_setting():
    assert gemini_client.optional_number("", float) is None
    assert gemini_client.optional_number(None, int) is None
    assert gemini_client.optional_number("0.5", float) == 0.5
    assert gemini_client.optional_number("42", int) == 42



def test_token_usage_is_logged(monkeypatch, caplog):
    def fake_generate_content(model, contents, config):
        usage = SimpleNamespace(prompt_token_count=6000, candidates_token_count=900, thoughts_token_count=400)
        return SimpleNamespace(model_version=model, usage_metadata=usage)

    monkeypatch.setattr(gemini_client.client.models, "generate_content", fake_generate_content)
    caplog.set_level(logging.INFO, logger="kira_asistani")
    generate_json("prompt", "system", None)

    # Thinking tokens are billed as output, so they are added to it.
    assert f"{gemini_client.TEXT_MODEL}: 6000 input, 1300 output tokens (400 thinking)" in caplog.text