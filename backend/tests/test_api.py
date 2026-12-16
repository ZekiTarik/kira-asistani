"""
API tests. The law retriever and the LLM are replaced with fakes:
  - FakeRetriever returns fixed candidate articles without any embedding call.
  - fake_generate_json answers like the LLM, based on the clause ids in the prompt.
"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

import app.analysis as analysis
import app.main as main
from app.gemini_client import AIServiceUnavailable

ARTICLE_344 = {
    "article_no": 344,
    "title": "Belirlenmesi",
    "heading_path": ["Kira bedeli", "Belirlenmesi"],
    "section": "Konut ve çatılı işyeri kiraları",
    "text": "Tarafların yenilenen kira dönemlerinde uygulanacak kira bedeline ilişkin anlaşmaları...",
}

CONTRACT = (
    "GENEL KOŞULLAR\n"
    "1- Kira bedeline her yıl yüzde 50 zam yapılır.\n"
    "2- Kiracı, kiralananı özenle kullanmak zorundadır.\n"
    "3- Kiraya veren (TC: 12345678901) kirayı TR12 0006 1005 1978 6457 8413 26 hesabına alır."
)


class FakeRetriever:
    def __init__(self):
        self.articles = {344: ARTICLE_344}
        self.queries = []  # texts that would be sent to the embedding API

    def search_many(self, sentences, k=5, *, quick=False, save_to_cache=True):
        assert save_to_cache is False, "the API must not cache user text"
        self.queries += sentences
        return [[ARTICLE_344] for _ in sentences]

    
def clause_ids_in(prompt):
    return [line.split("clause_id: ")[1].rstrip("]") for line in prompt.splitlines() if line.startswith("[clause_id:")]


def fake_generate_json(prompt, system_prompt, schema, *, quick=False, use_fallback=False):
    assert quick and use_fallback, "the API must use quick retries and the fallback model"
    analyses = [
        analysis.BatchClauseAnalysis(
            clause_id=clause_id,
            risk="red" if i == 0 else "green",
            cited_articles=[344, 999],  # 999 was never provided and must be dropped
            explanation="Test açıklaması.",
        )
        for i, clause_id in enumerate(clause_ids_in(prompt))
    ]
    return SimpleNamespace(parsed=analysis.BatchAnalysisResponse(analyses=analyses), model_version="fake-model")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "LawRetriever", FakeRetriever)
    monkeypatch.setattr(analysis, "generate_json", fake_generate_json)
    main.limiter.reset()  # each test starts with a fresh rate limit
    with TestClient(main.app) as test_client:  # "with" runs the startup (lifespan) code
        yield test_client


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_analyze_returns_clause_results(client):
    response = client.post("/analyze", json={"text": CONTRACT})

    assert response.status_code == 200
    body = response.json()
    assert [c["clause_id"] for c in body["clauses"]] == ["Genel 1", "Genel 2", "Genel 3"]
    assert body["summary"] == {"red": 1, "yellow": 0, "green": 2, "out_of_scope": 0}
    assert body["model_version"] == "fake-model"

    first = body["clauses"][0]
    assert first["risk"] == "red"
    # Only provided articles are cited, and their text comes from our data.
    assert [a["article_no"] for a in first["cited_articles"]] == [344]
    assert first["cited_articles"][0]["text"] == ARTICLE_344["text"]


def test_personal_data_never_reaches_the_model_but_the_report_shows_it(client, monkeypatch):
    prompts = []

    def recording(prompt, *args, **kwargs):
        prompts.append(prompt)
        return fake_generate_json(prompt, *args, **kwargs)

    monkeypatch.setattr(analysis, "generate_json", recording)
    third = client.post("/analyze", json={"text": CONTRACT}).json()["clauses"][2]
    sent = "".join(prompts) + "".join(client.app.state.retriever.queries)

    assert "[TCKN_1]" in sent and "[IBAN_1]" in sent
    assert "12345678901" not in sent and "TR12" not in sent
    assert "12345678901" in third["text"]  # the user sees their own clause as they wrote it


def test_rejects_too_short_text(client):
    assert client.post("/analyze", json={"text": "kısa"}).status_code == 422


def test_rejects_too_many_clauses(client):
    text = "\n".join(f"{i}- Kiracı bu maddeye göre yükümlüdür." for i in range(1, main.MAX_CLAUSES + 2))
    response = client.post("/analyze", json={"text": text})
    assert response.status_code == 413


def test_ai_unavailable_returns_503(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise AIServiceUnavailable("overloaded")

    monkeypatch.setattr(analysis, "generate_json", unavailable)
    response = client.post("/analyze", json={"text": CONTRACT})
    assert response.status_code == 503
    assert "yoğun" in response.json()["detail"]


def test_unexpected_error_returns_500_without_details(client, monkeypatch):
    def broken(*args, **kwargs):
        raise ValueError("internal detail that must not leak")

    monkeypatch.setattr(analysis, "generate_json", broken)
    response = client.post("/analyze", json={"text": CONTRACT})
    assert response.status_code == 500
    assert "internal detail" not in response.text


def test_rate_limit(client):
    limit = int(main.RATE_LIMIT_PER_IP.split("/")[0])
    for _ in range(limit):
        assert client.post("/analyze", json={"text": CONTRACT}).status_code == 200
    response = client.post("/analyze", json={"text": CONTRACT})
    assert response.status_code == 429




# ---------- /extract ----------

def test_extract_returns_text(client):
    response = client.post(
        "/extract", files={"file": ("sozlesme.txt", "1- Kiracı özenle kullanır.".encode("utf-8"), "text/plain")}
    )
    assert response.status_code == 200
    assert response.json() == {"filename": "sozlesme.txt", "text": "1- Kiracı özenle kullanır.", "clause_count": 1}


def test_extract_counts_clauses_like_the_analysis(client):
    # Clause 2 starts in the middle of a line. A simple line-by-line count finds 2 clauses;
    # the analysis splits it like this and finds 3, and the waiting message must say the same.
    text = "1- Kiracı özenle kullanır. 2- Kira her ayın beşinde ödenir.\n3- Depozito iade edilir."
    response = client.post("/extract", files={"file": ("sozlesme.txt", text.encode("utf-8"), "text/plain")})
    assert response.json()["clause_count"] == 3


def test_extract_rejects_unsupported_file(client):
    response = client.post("/extract", files={"file": ("foto.jpg", b"\xff\xd8\xff", "image/jpeg")})
    assert response.status_code == 415
    assert "PDF" in response.json()["detail"]


def test_extract_refuses_text_longer_than_analysis_limit(client):
    long_text = ("1- Kiracı bu maddeye uyar. " * 2000).encode("utf-8")  # > 25,000 characters
    response = client.post("/extract", files={"file": ("uzun.txt", long_text, "text/plain")})
    assert response.status_code == 413
    assert "çok uzun" in response.json()["detail"]



def test_rejects_documents_that_are_not_rental_contracts(client, monkeypatch):
    def must_not_be_called(*args, **kwargs):
        raise AssertionError("no AI call for a document that is not a rental contract")

    monkeypatch.setattr(analysis, "generate_json", must_not_be_called)
    text = "İŞ SÖZLEŞMESİ\n" + "1- İşçi, işverenin talimatlarına uymak zorundadır.\n" * 30
    response = client.post("/analyze", json={"text": text})

    assert response.status_code == 422
    assert "kira sözleşmesine benzemiyor" in response.json()["detail"]




# ---------- which model answered ----------

def answered_by(model):
    """A fake LLM whose answers say which model gave them."""
    def fake(prompt, *args, **kwargs):
        response = fake_generate_json(prompt, *args, **kwargs)
        response.model_version = model
        return response
    return fake


def test_report_says_when_the_fallback_model_answered(client, monkeypatch):
    monkeypatch.setattr(analysis, "generate_json", answered_by("gemini-3.5-flash-lite"))
    assert client.post("/analyze", json={"text": CONTRACT}).json()["fallback_used"] is True

    # Answers of the fallback model are not cached, so the main model answers the same contract again.
    monkeypatch.setattr(analysis, "generate_json", answered_by(main.TEXT_MODEL))
    assert client.post("/analyze", json={"text": CONTRACT}).json()["fallback_used"] is False


# ---------- result cache ----------

def test_same_contract_again_gives_the_same_report_without_calling_the_model(client, monkeypatch):
    calls = []

    def counting(prompt, *args, **kwargs):
        calls.append(prompt)
        return answered_by(main.TEXT_MODEL)(prompt, *args, **kwargs)

    monkeypatch.setattr(analysis, "generate_json", counting)
    first = client.post("/analyze", json={"text": CONTRACT}).json()
    second = client.post("/analyze", json={"text": CONTRACT}).json()

    assert second == first
    assert len(calls) == 1  # one batch for the first analysis, none for the second


def test_cached_report_shows_each_users_own_personal_data(client, monkeypatch):
    monkeypatch.setattr(analysis, "generate_json", answered_by(main.TEXT_MODEL))
    client.post("/analyze", json={"text": CONTRACT})

    def must_not_be_called(*args, **kwargs):
        raise AssertionError("the masked text is the same, so the cached result must be used")

    monkeypatch.setattr(analysis, "generate_json", must_not_be_called)
    other_person = CONTRACT.replace("12345678901", "10987654321")
    third = client.post("/analyze", json={"text": other_person}).json()["clauses"][2]

    assert "10987654321" in third["text"]
    assert "12345678901" not in third["text"]


def test_daily_budget_stops_analyses_for_the_day(client):
    client.app.state.daily_budget = main.DailyBudget(1)
    assert client.post("/analyze", json={"text": CONTRACT}).status_code == 200
    response = client.post("/analyze", json={"text": CONTRACT})
    assert response.status_code == 503
    assert "kapasitemiz doldu" in response.json()["detail"]


def test_default_daily_budget_is_small_enough_for_a_paid_api():
    # On a paid API this is the ceiling of what abuse can cost in a day.
    assert main.DAILY_ANALYSIS_LIMIT <= 25




def make_request(forwarded_for=None):
    headers = [(b"x-forwarded-for", forwarded_for.encode())] if forwarded_for else []
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 5000)})


def test_client_ip_ignores_forwarded_header_without_a_proxy(monkeypatch):
    # Locally there is no proxy, so the header could only come from the client itself.
    monkeypatch.setattr(main, "TRUSTED_PROXY_HOPS", 0)
    assert main.client_ip(make_request("1.2.3.4")) == "10.0.0.1"


def test_client_ip_uses_the_address_added_by_our_proxy(monkeypatch):
    # The client wrote 1.2.3.4 itself to dodge the limit; our proxy appended the real 5.6.7.8.
    monkeypatch.setattr(main, "TRUSTED_PROXY_HOPS", 1)
    assert main.client_ip(make_request("1.2.3.4, 5.6.7.8")) == "5.6.7.8"


def test_allowed_origins_ignore_spaces_and_empty_items():
    assert main.parse_origins("https://a.vercel.app, https://b.com,") == ["https://a.vercel.app", "https://b.com"]



def test_analysis_says_whether_the_contract_looks_like_a_commercial_lease(client):
    assert client.post("/analyze", json={"text": CONTRACT}).json()["commercial_lease"] is False
    shop = "Kiralananın ne için kullanılacağı: Dükkan\n" + CONTRACT
    assert client.post("/analyze", json={"text": shop}).json()["commercial_lease"] is True