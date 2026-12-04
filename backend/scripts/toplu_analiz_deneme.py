"""
Matbu formun tamamını tek bir sözleşme metni olarak toplu analizden geçirir
ve sonuçları risk etiketleriyle karşılaştırır.
Kullanım (backend klasöründeyken):  python -m scripts.toplu_analiz_deneme
"""
import json

from app.analiz import TOPLU_TALIMAT_SURUMU
from app.arama import KanunArama
from app.gemini import METIN_MODELI
from app.sozlesme import sozlesmeyi_analiz_et
from scripts.analiz_deneme import DOGRU_CEVAPLAR, SONUC_YOLU, TEST_SETI_YOLU, kayitli_sonuclar


def sozlesme_metni_olustur(test_seti):
    """Test setindeki maddelerden, gerçek bir sözleşme gibi numaralı bir metin oluşturur."""
    satirlar = []
    onceki_bolum = None
    for test in test_seti:
        bolum, no = test["kaynak"].split()  # "Genel 13" → ("Genel", "13")
        if bolum != onceki_bolum:
            satirlar.append(f"\n{bolum.upper()} KOŞULLAR")
            onceki_bolum = bolum
        satirlar.append(f"{no}- {test['cumle']}")
    return "\n".join(satirlar)


def main():
    print(f"Metin modeli: {METIN_MODELI} | Toplu talimat sürümü: {TOPLU_TALIMAT_SURUMU}")
    test_seti = json.loads(TEST_SETI_YOLU.read_text(encoding="utf-8"))
    tum_kayitlar = kayitli_sonuclar()

    def anahtar(kaynak):
        return (kaynak, METIN_MODELI, TOPLU_TALIMAT_SURUMU)

    if any(anahtar(t["kaynak"]) not in tum_kayitlar for t in test_seti):
        metin = sozlesme_metni_olustur(test_seti)
        print("Arama hazırlanıyor...")
        arama = KanunArama()
        print("Sözleşme analiz ediliyor...")
        sonuclar, model_surumu = sozlesmeyi_analiz_et(metin, arama)
        print(f"Sözleşme {len(sonuclar)} maddeye bölündü (test setinde {len(test_seti)} madde var).\n")

        etiketler = {t["kaynak"]: t["risk"] for t in test_seti}
        for sonuc in sonuclar:
            tum_kayitlar[anahtar(sonuc["madde_id"])] = {
                "model_surumu": model_surumu,
                "kaynak": sonuc["madde_id"],
                "etiket": etiketler.get(sonuc["madde_id"], "?"),
                "model": METIN_MODELI,
                "talimat_surumu": TOPLU_TALIMAT_SURUMU,
                **sonuc["analiz"].model_dump(),
            }
        SONUC_YOLU.write_text(
            json.dumps(list(tum_kayitlar.values()), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        print("Tüm sonuçlar kayıttan okunuyor.\n")

    kategori_sonuclari = {etiket: [0, 0] for etiket in DOGRU_CEVAPLAR}
    for test in test_seti:
        kayit = tum_kayitlar.get(anahtar(test["kaynak"]))
        if kayit is None:
            print(f"✗ {test['kaynak']}: sonuç yok (maddelere bölerken kaybolmuş olabilir)\n")
            continue
        kabul_edilenler = DOGRU_CEVAPLAR.get(test["risk"])
        if kabul_edilenler is None:
            isaret = "–"
        else:
            kategori_sonuclari[test["risk"]][1] += 1
            if kayit["risk"] in kabul_edilenler:
                kategori_sonuclari[test["risk"]][0] += 1
                isaret = "✓"
            else:
                isaret = "✗"
        print(f"{isaret} {test['kaynak']:<9} etiket: {test['risk']:<12} "
              f"model: {kayit['risk']:<8} maddeler: {kayit['ilgili_maddeler']}")
        print(f"     {kayit['aciklama']}\n")

    aciklamalar = {
        "riskli": "Riski yakalama (riskli → kırmızı/sarı)",
        "uygun": "Yanlış alarm vermeme (uygun → yeşil)",
        "kapsam_disi": "Kapsam dışını tanıma (→ ilgisiz)",
    }
    print("Sonuçlar:")
    for etiket, (dogru, sayi) in kategori_sonuclari.items():
        print(f"  {aciklamalar[etiket]:<42} {dogru}/{sayi}")


if __name__ == "__main__":
    main()