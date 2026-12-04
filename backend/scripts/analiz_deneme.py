"""
Analiz prototipini matbu form test setinde çalıştırır ve sonuçları risk etiketleriyle karşılaştırır.
Her maddenin sonucu hemen kaydedilir; tekrar çalıştırınca aynı model ve talimat sürümüyle
daha önce değerlendirilmiş maddeler atlanır.
Kullanım (backend klasöründeyken):  python -m scripts.analiz_deneme
"""
import json

from app.analiz import TALIMAT_SURUMU, maddeyi_analiz_et
from app.arama import KanunArama
from app.gemini import BACKEND_KLASORU, METIN_MODELI

TEST_SETI_YOLU = BACKEND_KLASORU / "data" / "test_seti_matbu.json"
SONUC_YOLU = BACKEND_KLASORU / "data" / "analiz_sonuclari.json"

# Test setindeki etiketin, modelin hangi cevaplarıyla "doğru" sayılacağı.
# "belirsiz" etiketli maddeler puanlanmaz, sadece incelenir.
DOGRU_CEVAPLAR = {
    "riskli": {"kirmizi", "sari"},
    "uygun": {"yesil"},
    "kapsam_disi": {"ilgisiz"},
}


def kayitli_sonuclar():
    """Daha önce kaydedilmiş tüm sonuçları {(kaynak, model, sürüm): kayıt} biçiminde döndürür."""
    if not SONUC_YOLU.exists():
        return {}
    kayitlar = json.loads(SONUC_YOLU.read_text(encoding="utf-8"))
    return {(k["kaynak"], k["model"], k["talimat_surumu"]): k for k in kayitlar}


def main():
    print(f"Metin modeli: {METIN_MODELI} | Talimat sürümü: {TALIMAT_SURUMU}")
    test_seti = json.loads(TEST_SETI_YOLU.read_text(encoding="utf-8"))
    tum_kayitlar = kayitli_sonuclar()
    arama = None  # Aramayı sadece gerçekten gerekirse hazırla.

        # Her etiket için [doğru, toplam] sayacı. Hata türlerini ayrı görmek için.
    kategori_sonuclari = {etiket: [0, 0] for etiket in DOGRU_CEVAPLAR}
    for sira, test in enumerate(test_seti, start=1):
        anahtar = (test["kaynak"], METIN_MODELI, TALIMAT_SURUMU)
        onceden_var = anahtar in tum_kayitlar

        if not onceden_var:
            if arama is None:
                print("Arama hazırlanıyor...\n")
                arama = KanunArama()
                analiz, model_surumu = maddeyi_analiz_et(test["cumle"], arama.ara(test["cumle"]))
            tum_kayitlar[anahtar] = {
                "model_surumu": model_surumu,
                "kaynak": test["kaynak"],
                "etiket": test["risk"],
                "model": METIN_MODELI,
                "talimat_surumu": TALIMAT_SURUMU,
                **analiz.model_dump(),
            }
            # Her maddeden sonra kaydet: kota dolsa bile buraya kadarki emek korunur.
            SONUC_YOLU.write_text(
                json.dumps(list(tum_kayitlar.values()), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        kayit = tum_kayitlar[anahtar]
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
        not_ = " (kayıttan)" if onceden_var else ""
        print(f"[{sira}/{len(test_seti)}] {isaret} {test['kaynak']:<9} etiket: {test['risk']:<12} "
              f"model: {kayit['risk']:<8} maddeler: {kayit['ilgili_maddeler']}{not_}")
        print(f"     {kayit['aciklama']}\n")

        aciklamalar = {
        "riskli": "Riski yakalama (riskli → kırmızı/sarı)",
        "uygun": "Yanlış alarm vermeme (uygun → yeşil)",
        "kapsam_disi": "Kapsam dışını tanıma (→ ilgisiz)",
    }
    print("Sonuçlar:")
    toplam_dogru = toplam = 0
    for etiket, (dogru, sayi) in kategori_sonuclari.items():
        print(f"  {aciklamalar[etiket]:<42} {dogru}/{sayi}")
        toplam_dogru += dogru
        toplam += sayi
    print(f"  {'Genel':<42} {toplam_dogru}/{toplam}  ('belirsiz' etiketliler hariç)")
    print(f"Önerilerle birlikte tüm cevaplar: {SONUC_YOLU}")


if __name__ == "__main__":
    main()