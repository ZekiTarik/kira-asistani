"""
TBK'nın PDF dosyasını düz metin dosyasına çevirir.
Dipnotları ve dipnot işaretlerini, ana metinden küçük puntoyla yazıldıkları için ayıklar.
Kullanım (backend klasöründeyken):  python scripts/pdf_to_text.py
"""
from pathlib import Path

import pdfplumber

BACKEND_KLASORU = Path(__file__).resolve().parent.parent
PDF_YOLU = BACKEND_KLASORU / "data" / "raw" / "tbk.pdf"
TXT_YOLU = BACKEND_KLASORU / "data" / "raw" / "tbk.txt"

# font_boyutlari.py ile ölçtük: madde metni 12 pt, dipnotlar 11 pt,
# dipnot işaretleri 7-9 pt. Bu eşiğin altındaki harfler ayıklanır.
ESIK_PUNTO = 11.5


def ana_metin_mi(nesne):
    """Harf değilse (çizgi, kutu vb.) dokunma; harfse boyutu eşiğin üstünde mi bak."""
    return nesne["object_type"] != "char" or nesne["size"] >= ESIK_PUNTO


def kucuk_yazi_mi(nesne):
    """Ayıklanacak harfler: eşiğin altındaki boyuttakiler."""
    return nesne["object_type"] == "char" and nesne["size"] < ESIK_PUNTO


def main():
    sayfa_metinleri = []

    with pdfplumber.open(PDF_YOLU) as pdf:
        print(f"PDF açıldı: {len(pdf.pages)} sayfa")

        for sayfa_no, sayfa in enumerate(pdf.pages, start=1):
            # Sadece ana metni tutan bir sayfa görünümü oluşturup onun metnini alıyoruz.
            metin = sayfa.filter(ana_metin_mi).extract_text() or ""
            sayfa_metinleri.append(metin)

            # Kontrol için: bu sayfadan neyi attığımızı ekrana yazdır.
            atilan = sayfa.filter(kucuk_yazi_mi).extract_text() or ""
            if atilan.strip():
                print(f"\n--- Sayfa {sayfa_no}: ayıklanan küçük yazı ---")
                print(atilan)

    tum_metin = "\n".join(sayfa_metinleri)
    TXT_YOLU.write_text(tum_metin, encoding="utf-8")

    print(f"\nMetin kaydedildi: {TXT_YOLU}")
    print(f"Toplam karakter sayısı: {len(tum_metin):,}")


if __name__ == "__main__":
    main()