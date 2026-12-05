from app.contract import split_into_clauses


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