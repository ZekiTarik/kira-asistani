"""
Analyzes a whole rental contract:
  1. Mask personal data (nothing personal reaches an external service)
  2. Split the text into clauses
  3. Find the relevant law articles for every clause (batched search)
  4. Let the LLM evaluate the clauses in batches (the batches are sent at the same time)
  5. If the LLM skipped a clause, evaluate it on its own
"""
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

import app.analysis as analysis
import app.gemini_client as gemini_client
from app.analysis import analyze_clause, analyze_clauses_batch
from app.masking import Masker
from app.result_cache import ResultCache

BATCH_SIZE = 10  # Number of clauses evaluated per request.

MAX_PARALLEL_BATCHES = 3  # Batches sent to the model at the same time (a 29-clause contract = 3 batches).

# TBK articles retrieved per clause. 7 would put an expected article in front of the model for all 92
# development clauses (5: 89/92), but more candidates made the model more critical: 6 and 7 added
# false alarms and scored lower overall in every run (Experiment 15).
CANDIDATE_ARTICLES = 5

logger = logging.getLogger("kira_asistani.contract")

class ContractTooLong(ValueError):
    """Raised when a contract has more clauses than allowed."""

# Words that appear in every rental contract: kira, kiracı, kiralayan, kiralanan, kiraya veren,
# and the older terms müstecir (tenant), mecur (the rented property) and icar (lease).
RENTAL_TERMS = re.compile(r"\b(?:kira\w*|müstecir\w*|mecur\w*|icar\w*)", re.IGNORECASE)
LONG_TEXT_CHARS = 1000


def looks_like_rental_contract(text):
    """
    A quick check without AI, so a whole document of another kind (an employment contract,
    a random PDF) is refused before it uses several API calls.
    Short texts always pass: a user may paste a single clause that names no party
    ("Kapılar ve pencereler sağlam teslim edilmiştir."), and it costs at most one call.
    Longer texts need at least three rental terms, since other contracts may mention rent
    once (for example a housing allowance in an employment contract).
    """
    if len(text) < LONG_TEXT_CHARS:
        return True
    return len(RENTAL_TERMS.findall(text)) >= 3



# Words that hardly ever appear in a residential lease. "İşyeri" and "ticari" are left out on purpose:
# residential leases often say the home "işyeri olarak kullanılamaz".
COMMERCIAL_TERMS = re.compile(r"\b(dükk[aâ]n|mağaza|stopaj|kdv|katma değer vergisi|vergi levhası)")
# The title, or a printed form's line on the use of the premises ("Kiralananın ne için kullanılacağı: Dükkan").
COMMERCIAL_USE = re.compile(
    r"işyeri kira sözleşmesi|(?:cinsi|kullanılacağı|kullanım amacı)\s*:\s*(?:iş ?yeri|dükk[aâ]n|mağaza|ofis|büro)"
)


def looks_like_commercial_lease(text):
    """
    A quick check without AI for a lease of a shop or an office. Such contracts are still analyzed
    (most TBK rules for homes also apply to roofed workplaces), but the report says that tax and
    commercial terms are outside the scope.
    """
    lowered = turkish_lower(text)
    if COMMERCIAL_USE.search(lowered):
        return True
    return len(set(COMMERCIAL_TERMS.findall(lowered))) >= 2


def turkish_lower(text):
    """Lower case with Turkish rules: Python's lower() turns "İ" into "i" plus a combining dot, "I" into "i"."""
    return text.replace("İ", "i").replace("I", "ı").lower()

# Clause starts such as "1- ...", "1. ...", "1) ...", "Madde 1 - ...".
CLAUSE_START = re.compile(r"^\s*(?:madde\s*)?(\d+)\s*[-.)–]\s*(.*)$", re.IGNORECASE)

# A clause number in the middle of a line, after the end of a sentence: "... zorundadır. 3- Kiracı ...".
# The number must be followed by an upper-case letter; split_into_clauses also checks that it is
# the NEXT number, so "15 gün" or "5. madde" inside a sentence is never treated as a clause start.
INLINE_CLAUSE_START = re.compile(r"(?<=[.;:])\s+(\d+)\s*[-.)–]\s*(?=[A-ZÇĞİÖŞÜ])")

# The closing statement of a contract: "İşbu Sözleşme; 21 genel ve 8 özel koşuldan ibaret olup ...
# 2 nüsha olarak imza altına alınmıştır." It is followed by the signature lines.
CLOSING_START = re.compile(r"^[İI]ş\s?bu(?:\s+sözleşme\b|\s*,)", re.IGNORECASE)  # also "İşbu, on sekiz genel ..."
CLOSING_WORDS = re.compile(r"imza|nüsha", re.IGNORECASE)


# A signature line under the contract: only party names such as "Kiraya Veren   Kiracı   Kefil".
SIGNATURE_LINE = re.compile(
    r"^(?:(?:kiraya\s+veren|kiralayan|kiracı|kefil|müteselsil|borçlu|garantör|imza|ve)\s*[:/]?\s*)+$",
    re.IGNORECASE,
)


# A page number at the foot of a PDF page: "2/4", "2 / 4".
PAGE_NUMBER = re.compile(r"^\d+\s*/\s*\d+$")

# Words that name a part of a contract, also inside a longer heading: "KİRA SÖZLEŞMESİ ÖZEL ŞARTLARI".
SECTION_WORDS = ("GENEL", "ÖZEL", "EK", "İLAVE")


def _section_name(heading):
    """
    "GENEL KOŞULLAR" -> "Genel", "KİRA SÖZLEŞMESİ ÖZEL ŞARTLARI" -> "Özel". Turkish-aware: Python's
    lower() turns "İ" into "i" plus a combining dot (so "KİRA" would read "Ki̇ra"), and "I" into "i".
    """
    words = heading.split()
    word = next((w for w in words if w in SECTION_WORDS), words[0])
    return word[0] + turkish_lower(word[1:])


def _is_heading(text):
    """An upper-case heading such as "GENEL KOŞULLAR" or, after a number, "KİRALANAN TAŞINMAZ"."""
    return text.isupper() and len(text) < 60 and not text.endswith(".")

def _is_closing_statement(lines, i):
    """True if lines[i] starts the closing statement (checked together with the next two lines)."""
    if not CLOSING_START.match(lines[i]):
        return False
    following = " ".join(lines[i : i + 3])
    return bool(CLOSING_WORDS.search(following))


def _split_inline_clauses(clause_id, number, text):
    """Splits "... zorundadır. 3- Kiracı ..." into separate clauses, if 3 is the next number."""
    prefix = clause_id[: -len(str(number))]  # "Genel 2" -> "Genel "
    parts = []
    while True:
        expected = number + 1
        match = next((m for m in INLINE_CLAUSE_START.finditer(text) if int(m.group(1)) == expected), None)
        if match is None:
            break
        parts.append({"clause_id": f"{prefix}{number}", "number": number, "text": text[: match.start()].strip()})
        number, text = expected, text[match.end():]
    parts.append({"clause_id": f"{prefix}{number}", "number": number, "text": text.strip()})
    return parts


def split_into_clauses(text):
    """
    Splits contract text into numbered clauses.
    Upper-case section headings ("GENEL KOŞULLAR") are prefixed to the clause id: "Genel 3".
    A clause number in the middle of a line is also a clause start if it is the next number.
    The closing statement ("İşbu Sözleşme ... imza altına alınmıştır") and signature lines are left out;
    an upper-case document title such as "KİRA SÖZLEŞMESİ" is not used as a section name.
    If no numbered clauses are found, each paragraph becomes a clause.
    """
    clauses = []
    section = ""
    in_closing = False
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for i, line in enumerate(lines):
        match = CLAUSE_START.match(line)
        if match and match.group(2).startswith((".", ",", ";", ":", ")")):
            match = None  # "323)." is the end of "(TBK m. 322–" carried over to a new line
        if SIGNATURE_LINE.match(line) or PAGE_NUMBER.match(line):
            continue  # "KİRAYA VEREN   KİRACI" and "2/4" under a clause or at the foot of a page
        if match and _is_heading(match.group(2)):
            # "4. ÖZEL HÜKÜMLER" heads a part, it is no clause. What follows until the next clause
            # (form fields, "5. TARAFLARIN İMZALARI" and the signatures) is not part of the last clause.
            section = _section_name(match.group(2))
            in_closing = True
        elif match:
            in_closing = False
            number = int(match.group(1))
            clause_id = f"{section} {number}".strip()
            clauses.append({"clause_id": clause_id, "number": number, "text": match.group(2)})
        elif _is_heading(line):
            # "KİRA SÖZLEŞMESİ" is the document title, not a section; "KİRA SÖZLEŞMESİ ÖZEL ŞARTLARI" is one.
            if "SÖZLEŞME" not in line or any(w in SECTION_WORDS for w in line.split()):
                section = _section_name(line)  # "GENEL KOŞULLAR" -> "Genel"
        elif in_closing:
            continue  # rest of the closing statement and the signature lines
        elif clauses and _is_closing_statement(lines, i):
            in_closing = True
        elif clauses:
            clauses[-1]["text"] += " " + line  # Continuation of the previous clause.

    # Second pass: split clauses that Word (or a copy-paste) merged into one line.
    clauses = [
        part
        for clause in clauses
        for part in _split_inline_clauses(clause["clause_id"], clause["number"], clause["text"])
    ]
    
    # Numbering that starts again (an appendix, a second "1-") would repeat an id, and the analysis of
    # one clause would overwrite the other's. Repeated ids get the occurrence number: "1", "1 (2)".
    seen = {}
    for clause in clauses:
        del clause["number"]  # only needed while splitting
        seen[clause["clause_id"]] = seen.get(clause["clause_id"], 0) + 1
        if seen[clause["clause_id"]] > 1:
            clause["clause_id"] += f" ({seen[clause['clause_id']]})"

    if not clauses:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        clauses = [{"clause_id": str(i), "text": p} for i, p in enumerate(paragraphs, start=1)]
    return clauses

def count_clauses(text):
    """The number of clauses analyze_contract will analyze: the same masking and splitting, no AI."""
    return len(split_into_clauses(Masker().mask(text)))

def analyze_contract(
    text, retriever, *, max_clauses=None, quick=False, use_fallback=False, cache_queries=True, result_cache=None
):
    """
    Returns ([{"clause_id", "text", "analysis"}, ...], actual model version).
    retriever: a ready LawRetriever instance.
    max_clauses: if set, longer contracts raise ContractTooLong before any API call.
    quick / use_fallback: see gemini_client.generate_json (the API turns both on).
    cache_queries: False for real users, so their clauses are never written to the disk cache.
    result_cache: a ResultCache; the same masked text then gets the same answer without an API call.
    """
    # KVKK: personal data is masked before the text is sent to any external service,
    # and put back only in the result returned to the user.
    masker = Masker()
    text = masker.mask(text)
    clauses = split_into_clauses(text)
    if max_clauses is not None and len(clauses) > max_clauses:
        raise ContractTooLong(f"{len(clauses)} clauses found; the limit is {max_clauses}.")

    
    cache_key = None
    if result_cache is not None:
        cache_key = ResultCache.key(
            text, gemini_client.TEXT_MODEL, analysis.BATCH_PROMPT_VERSION,
            gemini_client.THINKING_LEVEL, gemini_client.TEMPERATURE, gemini_client.SEED,
        )
        cached = result_cache.get(cache_key)
        if cached is not None:
            results, model_version = cached
            logger.info("%d clauses taken from the result cache", len(clauses))
            return _unmasked(clauses, results, masker), model_version
    
    candidate_lists = retriever.search_many(
        [c["text"] for c in clauses], k=CANDIDATE_ARTICLES, quick=quick, save_to_cache=cache_queries
    )
    for clause, candidates in zip(clauses, candidate_lists):
        clause["articles"] = candidates

        # The batches are independent, so they are sent at the same time: the analysis takes about as
    # long as the slowest batch instead of the sum of all batches. Each runs in its own thread.
    options = {"quick": quick, "use_fallback": use_fallback}
    batches = [clauses[i : i + BATCH_SIZE] for i in range(0, len(clauses), BATCH_SIZE)]
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=max(1, min(MAX_PARALLEL_BATCHES, len(batches)))) as pool:
        outcomes = list(pool.map(lambda batch: _analyze_batch(batch, options), batches))

    results, models = {}, []
    for batch_results, batch_models in outcomes:
        results.update(batch_results)
        models += [m for m in batch_models if m and m not in models]
    logger.info(
        "%d clauses in %d batches analyzed in %.1f s", len(clauses), len(batches), time.perf_counter() - started
    )

    
    model_version = ", ".join(models) or None  # more than one name if a fallback model answered a part
    # Only answers of the main model are kept: a report the fallback model wrote while the main model
    # was busy should not be shown again for an hour.
    if cache_key is not None and models and all(m.startswith(gemini_client.TEXT_MODEL) for m in models):
        result_cache.put(cache_key, (results, model_version))
    return _unmasked(clauses, results, masker), model_version


def _unmasked(clauses, results, masker):
    """The report for the user: clause texts and analyses with the real personal data put back."""
    return [
        {
            "clause_id": c["clause_id"],
            "text": masker.unmask(c["text"]),
            "analysis": _unmask_analysis(results[c["clause_id"]], masker),
        }
        for c in clauses
    ]


def _unmask_analysis(analysis, masker):
    """The model may repeat placeholders such as [KİŞİ_1]; the user sees the real values."""
    return analysis.model_copy(update={
        "explanation": masker.unmask(analysis.explanation),
        "suggestion": masker.unmask(analysis.suggestion),
    })


def _analyze_batch(batch, options):
    """Analyzes one batch; returns ({clause_id: analysis}, [models that answered])."""
    started = time.perf_counter()
    results, model_version = analyze_clauses_batch(batch, **options)
    models = [model_version]

    # Safety net: if the LLM skipped a clause, evaluate it on its own.
    for clause in batch:
        if clause["clause_id"] not in results:
            logger.warning("%s missing from batch response, analyzing it alone", clause["clause_id"])
            results[clause["clause_id"]], model_version = analyze_clause(
                clause["text"], clause["articles"], **options
            )
            models.append(model_version)

    logger.info(
        "Batch %s-%s: %d clauses in %.1f s (%s)",
        batch[0]["clause_id"], batch[-1]["clause_id"], len(batch), time.perf_counter() - started, model_version,
    )
    return results, models

