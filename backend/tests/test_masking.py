from app.masking import Masker, mask_personal_data


def test_masks_personal_data():
    text = (
        "TC: 12345678901, IBAN: TR12 0006 1005 1978 6457 8413 26, "
        "tel: 0532 123 45 67, (0212) 555 44 33, e-posta: ahmet.yilmaz@ornek.com"
    )
    masked = mask_personal_data(text)

    assert "[TCKN_1]" in masked
    assert "[IBAN_1]" in masked
    assert "[TELEFON_1]" in masked and "[TELEFON_2]" in masked  # two different numbers
    assert "[E-POSTA_1]" in masked
    for secret in ("12345678901", "TR12", "0532", "555 44 33", "ahmet.yilmaz"):
        assert secret not in masked


def test_does_not_mask_contract_numbers():
    # Amounts, days, dates and law numbers carry the meaning of the contract and must stay.
    text = "Kira bedeli 25.000 TL olup her ayın 5. günü ödenir. 20/2/1930 tarihli 1567 sayılı Kanun saklıdır."
    assert mask_personal_data(text) == text


def test_id_number_is_not_split_by_phone_pattern():
    # Regression test: the phone pattern used to cut 10 digits out of an 11-digit ID number.
    assert mask_personal_data("TC: 12345678901") == "TC: [TCKN_1]"


# ---------- names and addresses in labelled fields ----------

PARTIES = (
    "KİRA SÖZLEŞMESİ\n"
    "Kiraya veren: Ayşe Demir, T.C. Kimlik No: 12345678901\n"
    "Kiracının Adı Soyadı: Mehmet KAYA\n"
    "Kiralanan: Moda Mah. Örnek Sok. No: 5 Daire: 3 Kadıköy/İstanbul\n"
    "1- Kiraya veren Ayşe Demir, depozitoyu sözleşme sonunda iade eder.\n"
    "2- Kiracı Mehmet KAYA, kiralananı özenle kullanır.\n"
)


def test_masks_labelled_names_everywhere_in_the_text():
    masked = Masker().mask(PARTIES)

    for secret in ("Ayşe Demir", "Mehmet KAYA", "Moda Mah.", "Kadıköy"):
        assert secret not in masked
    # The same person gets the same placeholder in the header and in the clauses.
    assert masked.count("[KİŞİ_1]") == 2 and masked.count("[KİŞİ_2]") == 2
    assert "Kiralanan: [ADRES_1]" in masked


def test_unmask_restores_the_original_text():
    masker = Masker()
    assert masker.unmask(masker.mask(PARTIES)) == PARTIES


def test_clause_text_and_blank_forms_are_not_taken_for_names():
    text = (
        "Kiraya Verenin Adı Soyadı/ T.C. Kimlik No.\n"            # blank form field: no value
        "2- Kiracı aşağıdaki giderleri öder: Elektrik Su Doğalgaz\n"  # a clause, not a label line
    )
    assert mask_personal_data(text) == text