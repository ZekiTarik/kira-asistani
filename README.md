# Kiracı Kalkanı

> Formerly _Kira Asistanı_. The repository and the service addresses keep the old name.

[![CI](https://github.com/ZekiTarik/kira-asistani/actions/workflows/ci.yml/badge.svg)](https://github.com/ZekiTarik/kira-asistani/actions/workflows/ci.yml)

An AI assistant that flags risky clauses in Turkish residential rental contracts, grounds every
warning in the relevant article of the Turkish Code of Obligations (TBK, articles 299–356) and
suggests a lawful wording.

**Live demo:** [kira-asistani.vercel.app](https://kira-asistani.vercel.app) (the backend runs on a free instance, so the first analysis after a quiet period can take about a minute longer).

![The report of an analyzed contract](docs/screenshot.png)

Upload a PDF, Word or text file (or paste the text), review the extracted text, and get a report:
each clause is marked **red** (against the law), **yellow** (unclear or one-sided), **green**
(compliant) or **out of scope** (not governed by TBK rental law), with an explanation, the official
text of the cited articles and a suggested rewrite.

## How it works

1. **Check** that the text looks like a rental contract (no AI, no cost for wrong documents).
2. **Mask personal data** (names, addresses, ID numbers, IBANs, phone numbers, e-mails) with
   numbered placeholders before anything leaves the server; they are restored in the report.
3. **Split** the contract into clauses (numbered lists, inline numbering, sections, signature lines).
4. **Retrieve** the most relevant TBK articles for each clause: semantic search with
   `gemini-embedding-2` over paragraph-level chunks (RAG).
5. **Assess** the clauses in batches of 10, three batches in parallel, with `gemini-3.6-flash`
   (thinking level low, temperature 0, fixed seed). The model may only rely on the retrieved articles and returns a risk
   level, an explanation and a suggested wording. If the main model is unavailable, a fallback
   model answers and the report says so.
6. **Validate** the answer: article numbers that were not provided to the model are dropped,
   any clause the model skipped is re-analyzed on its own, and the article texts shown to the
   user come from our data, never from the model.

Every design choice is backed by a measurement: see [EXPERIMENTS.md](EXPERIMENTS.md).

## Measured results

On the development set, first 3 synthetic contracts with 78 hand-labeled clauses
([Experiments 6–13](EXPERIMENTS.md)):

| Metric                                  | Result                                   |
| --------------------------------------- | ---------------------------------------- |
| Risky clauses detected (red/yellow)     | 28 / 28 in every run                     |
| Compliant clauses without a false alarm | 34–36 / 37                               |
| Out-of-scope clauses recognized         | 6 / 8                                    |
| Overall (ambiguous clauses excluded)    | 68–70 / 73 over 5 runs (69.2 on average) |
| Cites one of the expected TBK articles  | 63 / 65 (97%)                            |
| Same label in all 5 runs                | 74 / 78                                  |
| Suggestions that remove the problem     | 23 / 23                                  |
| Time for a 60-clause contract           | 16.6 s                                   |
| Cost of a typical 29-clause contract    | about $0.06                              |

Since [Experiment 14](EXPERIMENTS.md) the development set has 100 clauses: 22 new clauses quoted
or adapted from Court of Cassation decisions or written from the statute, for rules the first 78
did not cover. With the final labels, all 11 new risky clauses were detected, none of the 7 new
compliant clauses got a false alarm, and every risky clause in all four contracts (39/39) was flagged.

The labels were made by me from the text of the law and have not yet been reviewed by a lawyer;
the remaining disagreements are listed in EXPERIMENTS.md.

## Privacy and abuse protection

- No user accounts, and contracts are never written to disk or a database. So that the same contract shows the
  same report when analyzed again, the masked report is kept in memory for at most an hour.
- Personal data is masked before the text is sent to the AI; user text is never cached or logged.
- The Gemini API is used on the paid tier, where prompts are not used to improve Google's products.
- Rate limits per client (5 analyses per hour) and a site-wide daily cap (25 analyses) put a known
  ceiling on cost; credits are prepaid without auto-reload. The client address is read only from the
  entries our host's proxies add, so it cannot be forged with a header.

## Limitations

- **Not legal advice.** Every report says so; important decisions need a lawyer.
- Residential rental contracts only, assessed against TBK 299–356. Other laws (e.g. the
  Condominium Law) are recognized as out of scope rather than assessed.
- Known errors on the test set: one retrieval miss and a few borderline labels (see EXPERIMENTS.md).

## Run locally

Requirements: Python 3.11, Node.js 26, a [Gemini API key](https://aistudio.google.com/apikey).

```powershell
# Backend (http://127.0.0.1:8000, API docs at /docs)
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then add your GEMINI_API_KEY to .env
fastapi dev app/main.py

# Frontend (http://localhost:3000), in a second terminal
cd frontend
npm ci
npm run dev
```

Tests: `pip install -r requirements-test.txt`, then `python -m pytest` in `backend`. They use fakes
and never call the API. CI runs them, plus lint, format, type checks and a build, on every pull request.

## Deployment

- **Backend:** [Render](https://render.com) (Frankfurt, free instance), with `/health` as the health check.
  It deploys automatically from `main` once CI has passed.
- **Frontend:** [Vercel](https://vercel.com), deploying from `main`; `NEXT_PUBLIC_API_URL` points to the backend.
- **Backend settings on the host:** `GEMINI_API_KEY`, `ALLOWED_ORIGINS` (the frontend address),
  `TRUSTED_PROXY_HOPS=3` and `PYTHON_VERSION=3.11.10`.

`TRUSTED_PROXY_HOPS` was measured rather than guessed. On Render a request passes Cloudflare and two
Render proxies, each appending to `X-Forwarded-For`, so the client's address is the third entry from
the right; anything further left can be written by the client. A request with a forged
`X-Forwarded-For: 1.2.3.4` header was still rate-limited under its real address.

## Project structure

```
backend/
├── app/            # API, masking, clause splitting, retrieval, analysis
├── scripts/        # data pipeline: TBK PDF -> structured JSON, precomputed article vectors
├── experiments/    # evaluation scripts behind EXPERIMENTS.md
├── tests/
└── data/
    ├── tbk_rental_articles.json   # TBK articles 299–356 with heading hierarchy
    └── eval/                      # labeled test contracts and saved results
frontend/
├── app/            # pages (analyzer, privacy notice)
├── components/     # upload, report
└── lib/            # API client and types
```

## Tech stack

- **Backend:** Python 3.11, FastAPI, Gemini API (`gemini-3.6-flash`, `gemini-embedding-2`), NumPy, slowapi
- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind CSS 4
- **Quality:** pytest, ESLint, Prettier, GitHub Actions CI

## Data source

The law text comes from the official legislation portal [mevzuat.gov.tr](https://www.mevzuat.gov.tr)
(Law No. 6098). Footnotes are removed during parsing based on font size.

## Türkçe özet

Kiracı Kalkanı, konut kira sözleşmelerindeki riskli maddeleri yapay zekâyla tespit eden, her uyarıyı
Türk Borçlar Kanunu'nun ilgili maddesine dayandıran ve kanuna uygun bir ifade öneren bir web
uygulamasıdır. Kişisel veriler maskelendikten sonra sözleşme maddelere bölünür, her madde için ilgili
kanun maddeleri anlamsal aramayla bulunur ve yapay zekâ yalnızca bu maddelere dayanarak değerlendirme
yapar. Sözleşmeler saklanmaz, kullanıcı hesabı yoktur.

> Bu uygulama hukuki tavsiye değildir. Önemli kararlar için bir avukata danışın.
