from app.contract import looks_like_commercial_lease, looks_like_rental_contract, split_into_clauses

def test_splits_numbered_clauses_with_sections():
    text = (
        "KİRA SÖZLEŞMESİ\n"
        "GENEL KOŞULLAR\n"
        "1- Kiracı, kiralananı özenle kullanmak zorundadır.\n"
        "2. Kiracı alt kiraya veremez\n"
        "devir ve temlik edemez.\n"
        "ÖZEL KOŞULLAR\n"
        "1) Kira her ayın 5'inde ödenir.\n"
    )
    clauses = split_into_clauses(text)

    assert [c["clause_id"] for c in clauses] == ["Genel 1", "Genel 2", "Özel 1"]
    # A line without a number is the continuation of the previous clause.
    assert clauses[1]["text"] == "Kiracı alt kiraya veremez devir ve temlik edemez."


def test_falls_back_to_paragraphs():
    text = "Birinci paragraf.\n\nİkinci paragraf\nikinci satır."
    clauses = split_into_clauses(text)

    assert [c["clause_id"] for c in clauses] == ["1", "2"]
    assert clauses[1]["text"] == "İkinci paragraf\nikinci satır."



def test_splits_next_clause_number_in_the_middle_of_a_line():
    # Word sometimes merges two clauses into one paragraph when text is pasted.
    text = (
        "GENEL KOŞULLAR\n"
        "1- Kiracı, kiralananı özenle kullanmak zorundadır.\n"
        "2- Kiracı, komşulara iyi niyetle davranır. 3- Kiracı alt kiraya veremez.\n"
        "4- Kiracı değişiklik yapamaz.\n"
    )
    clauses = split_into_clauses(text)

    assert [c["clause_id"] for c in clauses] == ["Genel 1", "Genel 2", "Genel 3", "Genel 4"]
    assert clauses[1]["text"] == "Kiracı, komşulara iyi niyetle davranır."
    assert clauses[2]["text"] == "Kiracı alt kiraya veremez."


def test_numbers_inside_a_sentence_are_not_clause_starts():
    # Only the NEXT number after punctuation starts a clause: "15 gün" and "5. madde" stay in the text.
    text = (
        "1- Kiracı bu işlemleri en geç 15 gün içinde yapar. 5. madde saklıdır.\n"
        "2- Kira her ayın 5'inde ödenir.\n"
    )
    clauses = split_into_clauses(text)

    assert [c["clause_id"] for c in clauses] == ["1", "2"]
    assert clauses[0]["text"] == "Kiracı bu işlemleri en geç 15 gün içinde yapar. 5. madde saklıdır."


def test_closing_statement_and_signatures_are_not_part_of_the_last_clause():
    text = (
        "ÖZEL KOŞULLAR\n"
        "8- Uyuşmazlıklarda Ankara mahkemeleri yetkilidir.\n"
        "İşbu Sözleşme; 21 (yirmi bir) genel ve 8 (sekiz) özel koşuldan ibaret olup\n"
        "../../20.. tarihinde 2 (iki) nüsha olarak imza altına alınmıştır.\n"
        "Kiracı Müteselsil Borçlu ve Kefil Kiralayan\n"
    )
    clauses = split_into_clauses(text)

    assert [c["clause_id"] for c in clauses] == ["Özel 8"]
    assert clauses[0]["text"] == "Uyuşmazlıklarda Ankara mahkemeleri yetkilidir."


def test_clause_that_mentions_this_contract_is_kept():
    # "İşbu sözleşme..." inside a clause is ordinary text, not the closing statement.
    text = (
        "5- Kefil, kiracının borçlarından sorumludur.\n"
        "İşbu sözleşmeden doğan damga vergisi kiracıya aittir.\n"
    )
    clauses = split_into_clauses(text)

    assert clauses[0]["text"] == (
        "Kefil, kiracının borçlarından sorumludur. İşbu sözleşmeden doğan damga vergisi kiracıya aittir."
    )



def test_recognizes_a_long_rental_contract():
    text = (
        "KİRA SÖZLEŞMESİ\n"
        + "1- Taraflar bu maddeye uyar.\n" * 60
        + "2- Kira her ayın 5'inde ödenir. Kiraya veren makbuz verir."
    )
    assert looks_like_rental_contract(text)


def test_rejects_a_long_document_of_another_kind():
    # An employment contract that mentions rent only once (a housing allowance).
    text = "İŞ SÖZLEŞMESİ\n" + "1- İşçi mesai saatlerine uyar.\n" * 60 + "2- İşçiye aylık kira yardımı yapılır."
    assert not looks_like_rental_contract(text)


def test_short_texts_always_pass():
    # A single pasted clause may name no party at all; the AI marks it if it is off-topic.
    assert looks_like_rental_contract("Kapılar, pencereler ve sıhhi tesisat sağlam olarak teslim edilmiştir.")



# ---------- analyze_contract: parallel batches ----------

import threading

import app.contract as contract

from app.analysis import ClauseAnalysis

class EmptyRetriever:
    def search_many(self, sentences, k=5, *, quick=False, save_to_cache=True):
        return [[] for _ in sentences]


def numbered_contract(count):
    return "\n".join(f"{i}- Kiracı {i}. yükümlülüğe uyar." for i in range(1, count + 1))


def fake_analysis(risk="green", explanation="Açıklama."):
    return ClauseAnalysis(risk=risk, cited_articles=[], explanation=explanation, suggestion=None)


def test_batches_are_analyzed_at_the_same_time(monkeypatch):
    # 25 clauses = 3 batches. Each fake batch waits until all three have started;
    # if they ran one after another, the barrier would time out and the test would fail.
    barrier = threading.Barrier(3, timeout=5)

    def fake_batch(items, **options):
        barrier.wait()
        return {item["clause_id"]: fake_analysis() for item in items}, "model-a"

    monkeypatch.setattr(contract, "analyze_clauses_batch", fake_batch)
    results, model_version = contract.analyze_contract(numbered_contract(25), EmptyRetriever())

    assert [r["clause_id"] for r in results] == [str(i) for i in range(1, 26)]  # original order kept
    assert model_version == "model-a"


def test_skipped_clause_is_analyzed_alone_and_models_are_reported(monkeypatch):
    def fake_batch(items, **options):
        answered = {item["clause_id"]: fake_analysis() for item in items if item["clause_id"] != "3"}
        return answered, "model-a"

    def fake_single(text, articles, **options):
        return fake_analysis("red"), "model-b"

    monkeypatch.setattr(contract, "analyze_clauses_batch", fake_batch)
    monkeypatch.setattr(contract, "analyze_clause", fake_single)
    results, model_version = contract.analyze_contract(numbered_contract(5), EmptyRetriever())

    assert results[2]["analysis"].risk == "red"  # clause 3 came from the safety net
    assert model_version == "model-a, model-b"  # both models are reported, so the UI can be honest

    

# ---------- headings and signatures (found by the larger evaluation set) ----------

def test_document_title_is_not_a_section():
    clauses = split_into_clauses("KİRA SÖZLEŞMESİ\nMadde 1 - Kiracı özenle kullanır.\nMadde 2 - Kira ayın 5'inde ödenir.")
    assert [c["clause_id"] for c in clauses] == ["1", "2"]


def test_section_names_keep_turkish_letters():
    # Python's lower() turns "İ" into "i" + a combining dot; section names must read naturally.
    text = "İLAVE ŞARTLAR\n1- Kiracı özenle kullanır.\nKİRA ŞARTLARI\n1- Kira ayın 5'inde ödenir."
    assert [c["clause_id"] for c in split_into_clauses(text)] == ["İlave 1", "Kira 1"]


def test_signature_line_is_not_part_of_the_last_clause():
    text = "1- Kiracı özenle kullanır.\n2- Uyuşmazlıklarda Ankara mahkemeleri yetkilidir.\nKiraya Veren      Kiracı"
    assert split_into_clauses(text)[-1]["text"] == "Uyuşmazlıklarda Ankara mahkemeleri yetkilidir."




def test_model_sees_placeholders_and_the_report_shows_the_real_names(monkeypatch):
    sent = []

    def fake_batch(items, **options):
        sent.extend(item["text"] for item in items)
        # The model repeats the (masked) clause in its explanation, as real answers often do.
        return {item["clause_id"]: fake_analysis(explanation=f"{item['text']} Uygundur.") for item in items}, "m"

    monkeypatch.setattr(contract, "analyze_clauses_batch", fake_batch)
    text = "Kiraya veren: Ayşe Demir\n1- Kiraya veren Ayşe Demir depozitoyu iade eder.\n2- Kiracı özenle kullanır."
    results, _ = contract.analyze_contract(text, EmptyRetriever())

    assert all("Ayşe" not in clause for clause in sent)
    assert results[0]["text"] == "Kiraya veren Ayşe Demir depozitoyu iade eder."
    assert results[0]["analysis"].explanation == "Kiraya veren Ayşe Demir depozitoyu iade eder. Uygundur."



def test_restarted_numbering_gets_unique_clause_ids():
    # An appendix often starts again from 1. Equal ids would let one clause's analysis
    # overwrite another's in the report.
    text = "1- Kiracı özenle kullanır.\n2- Kira ayın 5'inde ödenir.\nEk olarak:\n1- Depozito 6 aylık kiradır."
    assert [c["clause_id"] for c in split_into_clauses(text)] == ["1", "2", "1 (2)"]



def test_recognizes_a_commercial_lease_by_its_stated_use():
    # Printed forms state the use of the premises on a line of its own.
    assert looks_like_commercial_lease("Kiralananın ne için kullanılacağı: Dükkan\nKira bedeli aylık 40.000 TL.")
    assert looks_like_commercial_lease("İŞYERİ KİRA SÖZLEŞMESİ\nKiracı: ...")


def test_recognizes_a_commercial_lease_by_its_terms():
    assert looks_like_commercial_lease("Kira bedeline KDV eklenir. Kiracı, kira stopajını vergi dairesine yatırır.")


def test_a_home_that_may_not_be_used_as_a_workplace_is_not_a_commercial_lease():
    # Residential leases often forbid business use; naming it does not make them commercial.
    text = "Kiralanan konut olarak kullanılacak; işyeri olarak kullanılamaz ve ticari faaliyet yapılamaz."
    assert not looks_like_commercial_lease(text)


def test_one_commercial_word_is_not_enough():
    assert not looks_like_commercial_lease("Site aidatı KDV dahil olarak kiracı tarafından ödenir.")



# ---------- how many articles are retrieved per clause (Experiment 15) ----------

def test_each_clause_gets_the_configured_number_of_candidate_articles(monkeypatch):
    asked = []

    class RecordingRetriever:
        def search_many(self, sentences, k=5, *, quick=False, save_to_cache=True):
            asked.append(k)
            return [[] for _ in sentences]

    monkeypatch.setattr(contract, "analyze_clauses_batch",
                        lambda items, **options: ({i["clause_id"]: fake_analysis() for i in items}, "model-a"))
    contract.analyze_contract(numbered_contract(3), RecordingRetriever())

    assert asked == [contract.CANDIDATE_ARTICLES] and contract.CANDIDATE_ARTICLES == 5




# ---------- real templates found by the stress test (Experiment 16) ----------

def test_signature_lines_between_pages_are_not_sections():
    # PDF templates repeat "KİRAYA VEREN KİRACI" and a page number at the foot of every page.
    text = (
        "GENEL KOŞULLAR\n1- Kiracı özenle kullanır.\nKİRAYA VEREN KİRACI\n2/4\n"
        "2- Kira ayın 5'inde ödenir.\nKİRA SÖZLEŞMESİ ÖZEL ŞARTLARI\n1. Kiracı kedi besleyebilir."
    )
    clauses = split_into_clauses(text)
    assert [c["clause_id"] for c in clauses] == ["Genel 1", "Genel 2", "Özel 1"]
    assert clauses[0]["text"] == "Kiracı özenle kullanır."


def test_a_number_carried_over_to_a_new_line_is_not_a_clause_start():
    text = "1- Kiracı alt kiraya veremez (TBK m. 322–\n323).\n2- Kira ayın 5'inde ödenir."
    clauses = split_into_clauses(text)
    assert [c["clause_id"] for c in clauses] == ["1", "2"]
    assert clauses[0]["text"] == "Kiracı alt kiraya veremez (TBK m. 322– 323)."


def test_numbered_upper_case_headings_are_sections_not_clauses():
    text = (
        "1. KİRALANAN TAŞINMAZ\nİl / İlçe ..........\n4. ÖZEL HÜKÜMLER\n"
        "1. Kullanım: Kiracı özenle kullanır.\n2. Devir: Kiracı devredemez.\n5. TARAFLARIN İMZALARI\n"
        "Düzenleme tarihi: ..... / ..... / .....\nKİRAYA VEREN KİRACI"
    )
    clauses = split_into_clauses(text)
    assert [c["clause_id"] for c in clauses] == ["Özel 1", "Özel 2"]
    assert clauses[-1]["text"] == "Devir: Kiracı devredemez."  # the signature part is not a clause


def test_closing_statement_that_starts_with_a_comma_is_left_out():
    text = (
        "1- Kiracı özenle kullanır.\n"
        "İşbu, on sekiz genel ve on özel koşuldan oluşan sözleşmeyi iki nüsha olarak imzaladık."
    )
    assert split_into_clauses(text)[-1]["text"] == "Kiracı özenle kullanır."