"""
Evaluates contract clauses with an LLM, grounded in the TBK articles found by retrieval.
  analyze_clause          -> one clause, one request
  analyze_clauses_batch   -> several clauses, one request (used by the application)

The system prompt is intentionally in Turkish: it concerns Turkish law and the
explanations shown to users must be in Turkish.
"""
from typing import Literal

from pydantic import BaseModel, Field

from app.gemini_client import generate_json


class ClauseAnalysis(BaseModel):
    """Shape of the answer the LLM must return for one contract clause."""
    risk: Literal["red", "yellow", "green", "out_of_scope"]
    cited_articles: list[int] = Field(
        description="TBK article numbers the assessment relies on; only from the articles provided."
    )
    explanation: str = Field(description="Plain Turkish, at most 3 sentences.")
    suggestion: str | None = Field(
        default=None,
        description="If risk is red or yellow, a lawful alternative wording in Turkish; otherwise empty.",
    )


class BatchClauseAnalysis(ClauseAnalysis):
    """All ClauseAnalysis fields plus the id of the clause it belongs to."""
    clause_id: str = Field(description="The clause id given in the prompt.")


class BatchAnalysisResponse(BaseModel):
    analyses: list[BatchClauseAnalysis]


# prompts are never mixed. History: single v2 / batch v3 used Turkish risk codes
# (kirmizi/sari/yesil/ilgisiz); v3 / v4 are identical apart from the English codes;
# v4 / v5 add to rule 6 that a suggestion must meet every condition of the article;
# v5 / v6 make the suggestion mandatory for red/yellow and limit that check to the suggestion,
# because v5 also raised risk levels and left some suggestions empty (Experiment 8).
PROMPT_VERSION = 5        # single-clause analysis
BATCH_PROMPT_VERSION = 6  # batch analysis

COMMON_RULES = """Kurallar:
1. YALNIZCA sana verilen kanun maddelerine dayan. Başka kanun, madde ya da içtihat uydurma; hafızandan madde numarası verme.
2. Verilen maddelerin hiçbiri sözleşme maddesinin konusunu düzenlemiyorsa riski "out_of_scope" olarak belirle.
3. Risk seviyeleri:
   - "red": Madde, verilen kanun hükümlerine açıkça aykırı, geçersiz ya da kiracı aleyhine kanunun izin vermediği bir düzenleme içeriyor.
   - "yellow": Madde tamamen geçersiz değil ama belirsiz, yoruma açık ya da kısmen kanuna aykırı; dikkat edilmesi gerekiyor.
   - "green": Madde verilen kanun hükümlerine uygun.
   - "out_of_scope": Verilen kanun maddeleri bu konuyu düzenlemiyor.
4. Madde birden fazla konu içeriyorsa her konuyu ayrı değerlendir, riski en sorunlu konuya göre belirle ve açıklamada hangi kısmın sorunlu olduğunu söyle.
5. "explanation": Hukuk bilmeyen birinin anlayacağı sade Türkçeyle, en fazla 3 cümle; dayandığın kanun maddesine atıf yap.
6. "suggestion": Risk "red" veya "yellow" ise MUTLAKA doldur: maddenin kanuna uygun hale getirilmiş alternatif metnini Türkçe yaz; maddenin kanuna uygun bir hali yoksa "Bu madde sözleşmeden çıkarılmalıdır." yaz. "green" veya "out_of_scope" ise boş bırak. Öneriyi yazarken dayandığın kanun maddesinin bu konudaki bütün şartlarını (miktar, süre, şekil, ödeme ve saklama yöntemi gibi) karşıla ve maddenin kanuna aykırı kısmını hiçbir biçimde koruma; yalnızca göze batan sayıyı düzeltmekle yetinme. Bu kontrol yalnızca öneri metni içindir: bir maddenin riskini, kanundaki bir şartı tekrar etmediği için yükseltme (kural 8).
7. Sözleşmenin bir konut kira sözleşmesi olduğunu varsay.
8. Sözleşmenin bir konuda sessiz kalması tek başına risk değildir: Kanunun kiracıya tanıdığı bir koruma sözleşmede tekrar edilmemişse kanun hükmü yine de uygulanır. Bir maddeyi ancak kanuna aykırı bir şey söylüyorsa ya da kiracının kanuni bir hakkını kaldırıyor veya kısıtlıyorsa riskli say."""

SYSTEM_PROMPT = (
    "Sen Türk kira hukuku konusunda dikkatli bir asistansın. Görevin, bir kira sözleşmesindeki "
    "tek bir maddeyi, sana verilen Türk Borçlar Kanunu (TBK) maddelerine göre değerlendirmek.\n\n"
    + COMMON_RULES
)

BATCH_SYSTEM_PROMPT = (
    "Sen Türk kira hukuku konusunda dikkatli bir asistansın. Görevin, bir kira sözleşmesinden alınmış "
    "birden fazla maddeyi, her birine eşlik eden Türk Borçlar Kanunu (TBK) maddelerine göre değerlendirmek.\n\n"
    + COMMON_RULES
    + """
9. Her sözleşme maddesini birbirinden bağımsız değerlendir. Bir madde için yalnızca o maddenin "aday kanun maddeleri" listesindeki maddelere dayan.
10. İstemdeki her clause_id için tam olarak bir değerlendirme döndür; hiçbirini atlama.
11. Açıklamada iç işleyişten (sana hangi maddelerin verildiğinden) söz etme; doğrudan kanuna atıf yap."""
)


def _format_articles(articles):
    """Turns law articles into a single block of text for the LLM to read."""
    blocks = []
    for article in articles:
        heading = " > ".join(article["heading_path"])
        blocks.append(f"TBK Madde {article['article_no']} ({heading}):\n{article['text']}")
    return "\n\n".join(blocks)


def analyze_clause(clause_text, articles, *, quick=False, use_fallback=False):
    """
    Evaluates a single clause. Returns (ClauseAnalysis, actual model version).
    quick / use_fallback: see gemini_client.generate_json.
    """
    prompt = (
        f"SÖZLEŞME MADDESİ:\n{clause_text}\n\n"
        f"İLGİLİ OLABİLECEK KANUN MADDELERİ:\n{_format_articles(articles)}"
    )
    response = generate_json(prompt, SYSTEM_PROMPT, ClauseAnalysis, quick=quick, use_fallback=use_fallback)
    analysis = response.parsed or ClauseAnalysis.model_validate_json(response.text)

    # Guardrail: drop any article number the LLM cites that it was not given.
    provided = {a["article_no"] for a in articles}
    analysis.cited_articles = [no for no in analysis.cited_articles if no in provided]
    return analysis, response.model_version


def analyze_clauses_batch(items, *, quick=False, use_fallback=False):
    """
    Evaluates several contract clauses in a single request.
    items: [{"clause_id": "Genel 1", "text": "...", "articles": [...]}, ...]
    Returns ({clause_id: ClauseAnalysis}, actual model version).
    Clauses the LLM skipped are missing from the dict; the caller handles them.
    """
    # Write each candidate article once, even if several clauses share it, to keep the prompt short.
    all_articles = {}
    for item in items:
        for article in item["articles"]:
            all_articles[article["article_no"]] = article

    clause_blocks = []
    for item in items:
        candidates = ", ".join(str(a["article_no"]) for a in item["articles"])
        clause_blocks.append(
            f"[clause_id: {item['clause_id']}]\n{item['text']}\nAday kanun maddeleri: {candidates}"
        )

    prompt = (
        "DEĞERLENDİRİLECEK SÖZLEŞME MADDELERİ:\n\n" + "\n\n".join(clause_blocks)
        + "\n\nKANUN MADDELERİ:\n\n"
        + _format_articles(sorted(all_articles.values(), key=lambda a: a["article_no"]))
    )
    response = generate_json(
        prompt, BATCH_SYSTEM_PROMPT, BatchAnalysisResponse, quick=quick, use_fallback=use_fallback
    )
    batch = response.parsed or BatchAnalysisResponse.model_validate_json(response.text)

    # Guardrail: each answer may only cite the candidates provided for that clause.
    candidates_by_id = {item["clause_id"]: {a["article_no"] for a in item["articles"]} for item in items}
    results = {}
    for analysis in batch.analyses:
        if analysis.clause_id not in candidates_by_id or analysis.clause_id in results:
            continue  # Ignore unknown or duplicated ids.
        analysis.cited_articles = [
            no for no in analysis.cited_articles if no in candidates_by_id[analysis.clause_id]
        ]
        results[analysis.clause_id] = ClauseAnalysis(**analysis.model_dump(exclude={"clause_id"}))
    return results, response.model_version
