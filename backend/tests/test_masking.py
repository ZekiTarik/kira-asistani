from app.masking import mask_personal_data


def test_masks_personal_data():
    text = (
        "TC: 12345678901, IBAN: TR12 0006 1005 1978 6457 8413 26, "
        "tel: 0532 123 45 67, (0212) 555 44 33, e-posta: ahmet.yilmaz@ornek.com"
    )
    masked = mask_personal_data(text)

    assert "[TCKN]" in masked
    assert "[IBAN]" in masked
    assert masked.count("[TELEFON]") == 2
    assert "[E-POSTA]" in masked
    for secret in ("12345678901", "TR12", "0532", "555 44 33", "ahmet.yilmaz"):
        assert secret not in masked


def test_does_not_mask_contract_numbers():
    # Amounts, days, dates and law numbers carry the meaning of the contract and must stay.
    text = "Kira bedeli 25.000 TL olup her ayın 5. günü ödenir. 20/2/1930 tarihli 1567 sayılı Kanun saklıdır."
    assert mask_personal_data(text) == text


def test_id_number_is_not_split_by_phone_pattern():
    # Regression test: the phone pattern used to cut 10 digits out of an 11-digit ID number.
    assert mask_personal_data("TC: 12345678901") == "TC: [TCKN]"