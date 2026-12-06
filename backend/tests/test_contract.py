from app.contract import looks_like_rental_contract, split_into_clauses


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