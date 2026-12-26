"""
Kiracı Kalkanı API.
Run locally (from the backend folder):  fastapi dev app/main.py
Interactive documentation:              http://127.0.0.1:8000/docs
"""
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.contract import (
    ContractTooLong, analyze_contract, count_clauses, looks_like_commercial_lease, looks_like_rental_contract,
)
from app.extraction import MAX_FILE_BYTES, ExtractionError, extract_text
from app.gemini_client import TEXT_MODEL, AIServiceUnavailable
from app.result_cache import ResultCache
from app.retrieval import LawRetriever

# ---------- Limits (protect the API quota and our budget) ----------

MIN_CHARS = 50
MAX_CHARS = 25_000
MAX_CLAUSES = 60
RATE_LIMIT_PER_IP = os.getenv("RATE_LIMIT_PER_IP", "5/hour")
EXTRACT_RATE_LIMIT_PER_IP = os.getenv("EXTRACT_RATE_LIMIT_PER_IP", "30/hour")  
# no AI, so more generous
# Site-wide ceiling per day. With a paid API this is also the ceiling of what abuse can cost
# in a day (about 25 x the cost of one analysis, see the token log lines).
DAILY_ANALYSIS_LIMIT = int(os.getenv("DAILY_ANALYSIS_LIMIT", "25"))

# Recent results kept in memory, so the same contract analyzed again shows the same report
# (masked results only, never on disk; see app/result_cache.py and the privacy page).
RESULT_CACHE_ENTRIES = int(os.getenv("RESULT_CACHE_ENTRIES", "50"))
RESULT_CACHE_SECONDS = int(os.getenv("RESULT_CACHE_SECONDS", "3600"))

# Number of proxies in front of the server that append to X-Forwarded-For: 0 locally, set on the host.
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))


def parse_origins(value):
    """'https://a.com, https://b.com' -> ['https://a.com', 'https://b.com']"""
    return [origin.strip() for origin in value.split(",") if origin.strip()]


# Origins allowed to call the API from a browser (the web frontend). Comma-separated.
ALLOWED_ORIGINS = parse_origins(os.getenv("ALLOWED_ORIGINS", "http://localhost:3000"))

logger = logging.getLogger("kira_asistani")

# Show our own log lines (timings, warnings) in the server terminal. Only this project's logger is
# configured, so third-party libraries keep their default (quiet) settings.
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


DISCLAIMER = (
    "Bu analiz yapay zeka tarafından üretilmiştir ve hukuki tavsiye değildir. "
    "Önemli kararlar için bir avukata danışın."
)


class DailyBudget:
    """
    Site-wide cap on analyses per day, so even a bot attack has a known ceiling.
    Kept in memory: it resets when the server restarts, which is acceptable as a second
    line of defense next to the per-IP limit and the spending cap on the API account.
    """

    def __init__(self, limit):
        self.limit = limit
        self.day = None
        self.used = 0
        self.lock = threading.Lock()  # Requests can arrive at the same time.

    def try_consume(self):
        with self.lock:
            today = date.today()
            if self.day != today:
                self.day, self.used = today, 0
            if self.used >= self.limit:
                return False
            self.used += 1
            return True


# ---------- Request / response shapes (also shown on /docs) ----------

class AnalyzeRequest(BaseModel):
    text: str = Field(
        min_length=MIN_CHARS,
        max_length=MAX_CHARS,
        description="Full contract text. Numbered clauses (e.g. '1- ...') are detected automatically.",
    )


class ExtractResponse(BaseModel):
    filename: str
    text: str = Field(description="Text extracted from the file, to be reviewed by the user before analysis.")
    clause_count: int = Field(description="Number of clauses the analysis will find in this text (no AI involved).")


class CitedArticle(BaseModel):
    article_no: int
    title: str
    heading_path: list[str]
    text: str = Field(description="Official text of the article, taken from our data, never from the LLM.")


class ClauseResult(BaseModel):
    clause_id: str
    text: str
    risk: Literal["red", "yellow", "green", "out_of_scope"]
    explanation: str
    suggestion: str | None
    cited_articles: list[CitedArticle]


class AnalyzeResponse(BaseModel):
    clauses: list[ClauseResult]
    summary: dict[str, int] = Field(description="Number of clauses per risk level.")
    model_version: str | None = Field(description="The model that actually answered (may be the fallback).")
    fallback_used: bool = Field(
        description="True if the fallback model answered part of the contract; the report then says so."
    )
    commercial_lease: bool = Field(
        description="True if the contract looks like a lease of a shop or an office; the report then notes the scope."
    )
    disclaimer: str


# ---------- Application ----------

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once at startup: load the law articles and their vectors, then serve requests.
    app.state.retriever = LawRetriever()
    app.state.daily_budget = DailyBudget(DAILY_ANALYSIS_LIMIT)
    app.state.result_cache = ResultCache(RESULT_CACHE_ENTRIES, RESULT_CACHE_SECONDS)
    yield



def client_ip(request: Request):
    """
    The address rate limits are counted per. Behind a proxy every request seems to come from the
    proxy, so the client's address is read from X-Forwarded-For. Only the entries our own proxies
    appended (on the right) are trusted: anything to their left can be written by the client.
    """
    if TRUSTED_PROXY_HOPS > 0:
        hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
        if len(hops) >= TRUSTED_PROXY_HOPS:
            return hops[-TRUSTED_PROXY_HOPS]
    return get_remote_address(request)


limiter = Limiter(key_func=client_ip)

# The title appears on the auto-generated documentation page (/docs).
app = FastAPI(title="Kiracı Kalkanı API", lifespan=lifespan)
app.state.limiter = limiter
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RateLimitExceeded)
def rate_limit_exceeded(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Çok fazla istek gönderdiniz. Lütfen bir süre sonra tekrar deneyin."},
    )


# Health check: lets us (and the hosting platform) see that the server is up.
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/extract", response_model=ExtractResponse)
@limiter.limit(EXTRACT_RATE_LIMIT_PER_IP)
def extract(request: Request, file: UploadFile = File(description="A .pdf, .docx or .txt contract file")):
    # Read at most one byte more than the limit: enough to detect an oversized file
    # without loading all of it into memory. The file is never stored.
    data = file.file.read(MAX_FILE_BYTES + 1)
    try:
        text = extract_text(file.filename, data)
    except ExtractionError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error))

    # Refuse instead of silently cutting the text: the last clauses would never be analyzed.
    if len(text) > MAX_CHARS:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Dosyadaki metin çok uzun ({len(text):,} karakter). En fazla {MAX_CHARS:,} karakter "
                "analiz edilebilir; yalnızca sözleşme maddelerini kopyalayıp yapıştırmayı deneyin."
            ).replace(",", "."),
        )
    return ExtractResponse(filename=file.filename or "", text=text, clause_count=count_clauses(text))


@app.post("/analyze", response_model=AnalyzeResponse)
@limiter.limit(RATE_LIMIT_PER_IP)
def analyze(request: Request, body: AnalyzeRequest):
    # A plain "def" (not "async def") is intentional: the Gemini calls are blocking,
    # and FastAPI runs plain functions in a thread pool so other requests are not held up.
    # Checked first, so a wrong document uses neither the daily budget nor the AI quota.
    if not looks_like_rental_contract(body.text):
        raise HTTPException(
            status_code=422,
            detail=(
                "Bu metin bir kira sözleşmesine benzemiyor. Kiracı Kalkanı yalnızca konut kira "
                "sözleşmelerini inceler; kira sözleşmenizin metnini yapıştırın ya da dosyasını yükleyin."
            ),
        )
    
    if not request.app.state.daily_budget.try_consume():
        raise HTTPException(
            status_code=503,
            detail="Bugünlük analiz kapasitemiz doldu. Lütfen yarın tekrar deneyin.",
        )

    retriever = request.app.state.retriever
    try:
        analyzed, model_version = analyze_contract(
            body.text,
            retriever,
            max_clauses=MAX_CLAUSES,
            quick=True,            # short retries: users should not wait minutes
            use_fallback=True,     # try the fallback model if the main one is unavailable
            cache_queries=False,   # never write a user's contract text to disk
            result_cache=request.app.state.result_cache,
        )
    except ContractTooLong:
        raise HTTPException(
            status_code=413,
            detail=f"Sözleşme çok uzun. En fazla {MAX_CLAUSES} madde analiz edilebilir.",
        )
    except AIServiceUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Yapay zeka servisi şu an yoğun. Lütfen birkaç dakika sonra tekrar deneyin.",
        )
    except Exception:
        # Unexpected errors: log the details for us, show a short message to the user.
        # (The log never contains the contract text, only the error and where it happened.)
        logger.exception("Unexpected error during analysis")
        raise HTTPException(status_code=500, detail="Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.")

    clauses = []
    summary = {"red": 0, "yellow": 0, "green": 0, "out_of_scope": 0}
    for item in analyzed:
        analysis = item["analysis"]
        summary[analysis.risk] += 1
        clauses.append(ClauseResult(
            clause_id=item["clause_id"],
            text=item["text"],
            risk=analysis.risk,
            explanation=analysis.explanation,
            suggestion=analysis.suggestion,
            # Article texts come from our own data, so users never see invented law text.
            cited_articles=[
                CitedArticle(**{k: retriever.articles[no][k] for k in ("article_no", "title", "heading_path", "text")})
                for no in analysis.cited_articles
            ],
        ))

    # model_version lists every model that answered ("a, b"); anything but the main model is a fallback.
    fallback_used = any(not v.startswith(TEXT_MODEL) for v in (model_version or "").split(", ") if v)
    return AnalyzeResponse(
        clauses=clauses, summary=summary, model_version=model_version,
        fallback_used=fallback_used, commercial_lease=looks_like_commercial_lease(body.text), disclaimer=DISCLAIMER,
    )