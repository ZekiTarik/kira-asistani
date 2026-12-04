"""
Sözleşme metnindeki kalıbı belli kişisel verileri (IBAN, e-posta, telefon, TCKN) maskeler.
Not: Ad, soyad ve adres gibi kalıbı olmayan veriler bu yöntemle yakalanamaz.
Deneme:  python -m app.maskeleme
"""
import re

# Sıra önemli: Önce uzun ve kesin kalıplar (IBAN, e-posta), sonra TCKN, en son telefon.
# (?<!\d) → "öncesinde rakam olmasın", (?!\d) → "sonrasında rakam olmasın".
# Bu iki koşul, bir kalıbın daha uzun bir sayının ortasından parça koparmasını engeller.
KALIPLAR = [
    # TR + 24 rakam; aralarında boşluk olabilir: TR12 0006 1005 1978 6457 8413 26
    ("[IBAN]", re.compile(r"\bTR\s?\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)),
    ("[E-POSTA]", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    # 11 haneli, 0 ile başlamayan sayı (TC kimlik numarası biçimi)
    ("[TCKN]", re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")),
    # +90 532 123 45 67, 0532 123 4567, (0212) 123 45 67 gibi biçimler
    ("[TELEFON]", re.compile(r"(?<!\d)(?:\+90[\s-]?)?\(?0?\d{3}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")),
]


def kisisel_verileri_maskele(metin):
    for etiket, kalip in KALIPLAR:
        metin = kalip.sub(etiket, metin)
    return metin


if __name__ == "__main__":
    ornek = (
        "Kiraya veren Ahmet Yılmaz (TC: 12345678901), kira bedelini TR12 0006 1005 1978 6457 8413 26 "
        "numaralı hesaba yatıracaktır. İletişim: 0532 123 45 67, (0212) 555 44 33, ahmet.yilmaz@ornek.com. "
        "Kira bedeli 25.000 TL olup her ayın 5. günü ödenir. 20/2/1930 tarihli 1567 sayılı Kanun saklıdır."
    )
    print("ÖNCE :", ornek)
    print("SONRA:", kisisel_verileri_maskele(ornek))