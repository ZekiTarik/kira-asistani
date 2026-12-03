"""
Embedding modellerini ve parçalama yöntemlerini test seti üzerinde karşılaştırır.
Parçalama yöntemleri:
  madde → her madde tek bir vektör
  fikra → her fıkra ayrı bir vektör; maddenin puanı en iyi fıkrasının puanı
Ölçüler:
  İsabet@1 → doğru madde ilk sırada mı?
  İsabet@5 → doğru madde ilk 5 sonucun içinde mi?
Kullanım (backend klasöründeyken):  python scripts/modelleri_karsilastir.py
"""
import json
import os
import time
from pathlib import Path

# Windows'taki zararsız "symlinks" uyarısını kapat (kütüphaneyi yüklemeden önce ayarlanmalı).
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from sentence_transformers import SentenceTransformer  # noqa: E402

BACKEND_KLASORU = Path(__file__).resolve().parent.parent
MADDELER_YOLU = BACKEND_KLASORU / "data" / "tbk_kira.json"
TEST_SETI_YOLU = BACKEND_KLASORU / "data" / "test_seti.json"

MODELLER = [
    {"ad": "intfloat/multilingual-e5-base", "sorgu_on_eki": "query: ", "belge_on_eki": "passage: "},
    {"ad": "BAAI/bge-m3", "sorgu_on_eki": "", "belge_on_eki": ""},
]
PARCALAMA_YONTEMLERI = ["madde", "fikra"]


def parcalari_olustur(maddeler, yontem):
    """Maddeleri, seçilen yönteme göre aranacak parçalara böler."""
    parcalar = []
    for madde in maddeler:
        baslik = " > ".join(madde["baslik_yolu"])
        if yontem == "madde":
            metinler = [madde["metin"]]
        else:
            metinler = madde["metin"].split("\n")  # Fıkralar \n ile ayrılmıştı.
        for metin in metinler:
            # Her parçaya başlık yolunu da ekliyoruz; fıkra tek başına bağlamını kaybetmesin.
            parcalar.append({"madde_no": madde["madde_no"], "metin": f"{baslik}\n{metin}"})
    return parcalar


def ilk_5_madde(benzerlikler, parcalar):
    """Parça puanlarından madde sıralaması çıkarır: her maddenin puanı, en iyi parçasının puanı."""
    madde_puanlari = {}
    for j, puan in enumerate(benzerlikler):
        no = parcalar[j]["madde_no"]
        if no not in madde_puanlari or puan > madde_puanlari[no]:
            madde_puanlari[no] = puan
    sirali = sorted(madde_puanlari, key=madde_puanlari.get, reverse=True)
    return sirali[:5]


def degerlendir(model, model_bilgisi, parcalar, test_seti):
    parca_vektorleri = model.encode(
        [model_bilgisi["belge_on_eki"] + p["metin"] for p in parcalar],
        normalize_embeddings=True,
    )
    cumle_vektorleri = model.encode(
        [model_bilgisi["sorgu_on_eki"] + t["cumle"] for t in test_seti],
        normalize_embeddings=True,
    )
    benzerlik_tablosu = cumle_vektorleri @ parca_vektorleri.T

    isabet_1 = 0
    isabet_5 = 0
    kacirilanlar = []
    for i, test in enumerate(test_seti):
        ilk_5 = ilk_5_madde(benzerlik_tablosu[i], parcalar)
        if ilk_5[0] in test["beklenen"]:
            isabet_1 += 1
        if any(no in test["beklenen"] for no in ilk_5):
            isabet_5 += 1
        else:
            kacirilanlar.append((test["cumle"], test["beklenen"], ilk_5))
    return isabet_1, isabet_5, kacirilanlar


def main():
    maddeler = json.loads(MADDELER_YOLU.read_text(encoding="utf-8"))
    test_seti = json.loads(TEST_SETI_YOLU.read_text(encoding="utf-8"))
    toplam = len(test_seti)
    print(f"{len(maddeler)} madde, {toplam} test cümlesi yüklendi.\n")

    sonuclar = []
    for model_bilgisi in MODELLER:
        model = SentenceTransformer(model_bilgisi["ad"])  # Modeli bir kez yükle, iki yöntemde kullan.
        for yontem in PARCALAMA_YONTEMLERI:
            parcalar = parcalari_olustur(maddeler, yontem)
            baslangic = time.time()
            isabet_1, isabet_5, kacirilanlar = degerlendir(model, model_bilgisi, parcalar, test_seti)
            sure = time.time() - baslangic
            sonuclar.append((model_bilgisi["ad"], yontem, len(parcalar), isabet_1, isabet_5, sure))

            print(f"=== {model_bilgisi['ad']} | {yontem} ({len(parcalar)} parça) ===")
            print(f"İsabet@1: {isabet_1}/{toplam}   İsabet@5: {isabet_5}/{toplam}   ({sure:.1f} sn)")
            for cumle, beklenen, ilk_5 in kacirilanlar:
                print(f"   ✗ {cumle}  beklenen: {beklenen}  bulunan: {ilk_5}")
            print()

    print("=" * 80)
    print(f"{'Model':<32}{'Yöntem':<8}{'Parça':>7}{'İsabet@1':>11}{'İsabet@5':>11}{'Süre':>10}")
    for ad, yontem, parca_sayisi, i1, i5, sure in sonuclar:
        print(f"{ad:<32}{yontem:<8}{parca_sayisi:>7}{f'{i1}/{toplam}':>11}{f'{i5}/{toplam}':>11}{f'{sure:.1f} sn':>10}")


if __name__ == "__main__":
    main()