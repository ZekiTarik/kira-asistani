# Kira Asistanı

[![CI](https://github.com/ZekiTarik/kira-asistani/actions/workflows/ci.yml/badge.svg)](https://github.com/ZekiTarik/kira-asistani/actions/workflows/ci.yml)

An AI assistant that flags risky clauses in Turkish residential rental contracts and grounds
every warning in the relevant article of the Turkish Code of Obligations (TBK).

> 🚧 Work in progress.

## How it works

1. **Mask personal data** (ID numbers, IBANs, phone numbers, e-mails) before anything leaves the server.
2. **Split** the contract into clauses.
3. **Retrieve** the most relevant TBK articles for each clause (RAG, semantic search with `gemini-embedding-2`).
4. **Assess** the clauses in batches with an LLM that may only rely on the retrieved articles,
   returning a risk level, a plain-language explanation and a suggested lawful wording.
5. **Validate** the answer: article numbers that were not provided to the model are dropped,
   and any clause the model skipped is re-analyzed on its own.

Every design choice is backed by a measurement — see [EXPERIMENTS.md](EXPERIMENTS.md).

## Project structure

```
backend/
├── app/            # application code (retrieval, analysis, masking, API)
├── scripts/        # data pipeline: TBK PDF -> clean, structured JSON
├── experiments/    # evaluation scripts behind EXPERIMENTS.md
└── data/
    ├── tbk_rental_articles.json   # TBK articles 299–356 with heading hierarchy
    └── eval/                      # test sets and saved evaluation results
```

## Tech stack

- **Backend:** Python, FastAPI, Gemini API (`gemini-embedding-2`, Gemini Flash)
- **Database:** PostgreSQL + pgvector (planned)
- **Frontend:** Next.js, Tailwind CSS (planned)
- **Mobile:** Capacitor (planned)

## Data source

The law text comes from the official legislation portal [mevzuat.gov.tr](https://www.mevzuat.gov.tr)
(Law No. 6098). Footnotes are removed during parsing based on font size.

## Türkçe özet

Kira Asistanı, konut kira sözleşmelerindeki riskli maddeleri yapay zekayla tespit eden ve her
uyarıyı Türk Borçlar Kanunu'ndaki ilgili maddeye dayandıran bir uygulamadır. Kişisel veriler
maskelendikten sonra sözleşme maddelere bölünür, her madde için ilgili kanun maddeleri anlamsal
aramayla bulunur ve yapay zeka yalnızca bu maddelere dayanarak risk değerlendirmesi yapar.

> Bu uygulama hukuki tavsiye değildir.
