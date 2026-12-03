import json
import os
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types

BACKEND_KLASORU = Path(__file__).resolve().parent.parent
MADDELER_YOLU = BACKEND_KLASORU / "data" / "tbk_kira.json"
TEST_SETLERI = {
    "sentetik": BACKEND_KLASORU / "data" / "test_seti.json",
    "matbu_form": BACKEND_KLASORU / "data" / "test_seti_matbu.json",
}
ONBELLEK_KLASORU = BACKEND_KLASORU / "data" / "onbellek"

load_dotenv(BACKEND_KLASORU / ".env")
istemci = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELLER = ["gemini-embedding-001", "gemini-embedding-2"]
PARCALAMA_YONTEMLERI = ["madde", "fikra"]
VEKTOR_BOYUTU = 768
GRUP_BUYUKLUGU = 20  # Tek istekte kaç metin gönderileceği.


# ---------- Metinleri modele uygun biçime sokma ----------

def belge_metni(model_adi, baslik, icerik):
    if model_adi == "gemini-embedding-2":
        return f"title: {baslik} | text: {icerik}"
    return f"{baslik}\n{icerik}"


def sorgu_metni(model_adi, cumle):
    if model_adi == "gemini-embedding-2":
        return f"task: search result | query: {cumle}"
    return cumle


# ---------- API çağrısı ----------

def api_ile_vektorle(model_adi, metinler, gorev):
    """Bir grup metni API'ye gönderip vektörlerini döndürür. Hız sınırında bekleyip tekrar dener."""
    ayarlar = {"output_dimensionality": VEKTOR_BOYUTU}
    if model_adi == "gemini-embedding-001":
        ayarlar["task_type"] = "RETRIEVAL_QUERY" if gorev == "sorgu" else "RETRIEVAL_DOCUMENT"
        icerik = metinler
    else:
        # gemini-embedding-2: her metin ayrı bir Content olmalı, yoksa tek bir birleşik vektör döner.
        icerik = [types.Content(parts=[types.Part(text=m)]) for m in metinler]

    for deneme in range(5):
        try:
            cevap = istemci.models.embed_content(
                model=model_adi,
                contents=icerik,
                config=types.EmbedContentConfig(**ayarlar),
            )
            return [e.values for e in cevap.embeddings]
        except Exception as hata:
            if "429" in str(hata) or "RESOURCE_EXHAUSTED" in str(hata):
                bekleme = 30 * (deneme + 1)
                print(f"   Hız sınırına takıldık, {bekleme} sn bekleniyor...")
                time.sleep(bekleme)
            else:
                raise
    raise RuntimeError("Hız sınırı 5 denemede aşılamadı.")


# ---------- Önbellekli vektörleme ----------

def vektorle(model_adi, metinler, gorev):
    """Metinleri vektöre çevirir. Daha önce hesaplananları önbellekten okur."""
    ONBELLEK_KLASORU.mkdir(parents=True, exist_ok=True)
    onbellek_yolu = ONBELLEK_KLASORU / f"{model_adi}_{VEKTOR_BOYUTU}.json"
    onbellek = json.loads(onbellek_yolu.read_text(encoding="utf-8")) if onbellek_yolu.exists() else {}

    def anahtar(metin):
        return f"{gorev}|{metin}"  # Aynı metnin sorgu ve belge vektörleri farklı olabilir.

    eksikler = list(dict.fromkeys(m for m in metinler if anahtar(m) not in onbellek))
    if eksikler:
        print(f"   API'den {len(eksikler)} yeni vektör isteniyor ({gorev})...")
    for i in range(0, len(eksikler), GRUP_BUYUKLUGU):
        grup = eksikler[i : i + GRUP_BUYUKLUGU]
        for metin, vektor in zip(grup, api_ile_vektorle(model_adi, grup, gorev)):
            onbellek[anahtar(metin)] = vektor
        # Her gruptan sonra kaydet: yarıda kesilirse emek boşa gitmesin.
        onbellek_yolu.write_text(json.dumps(onbellek), encoding="utf-8")

    dizi = np.array([onbellek[anahtar(m)] for m in metinler])
    return dizi / np.linalg.norm(dizi, axis=1, keepdims=True)  # Uzunluğu 1'e eşitle.


# ---------- Değerlendirme (modelleri_karsilastir.py ile aynı mantık) ----------

def parcalari_olustur(maddeler, yontem):
    parcalar = []
    for madde in maddeler:
        baslik = " > ".join(madde["baslik_yolu"])
        metinler = [madde["metin"]] if yontem == "madde" else madde["metin"].split("\n")
        for metin in metinler:
            parcalar.append({"madde_no": madde["madde_no"], "baslik": baslik, "metin": metin})
    return parcalar


def ilk_5_madde(benzerlikler, parcalar):
    madde_puanlari = {}
    for j, puan in enumerate(benzerlikler):
        no = parcalar[j]["madde_no"]
        if no not in madde_puanlari or puan > madde_puanlari[no]:
            madde_puanlari[no] = puan
    return sorted(madde_puanlari, key=madde_puanlari.get, reverse=True)[:5]


def degerlendir(model_adi, yontem, maddeler, test_seti):
    sorgu_vektorleri = vektorle(
        model_adi, [sorgu_metni(model_adi, t["cumle"]) for t in test_seti], "sorgu"
    )
    parcalar = parcalari_olustur(maddeler, yontem)
    parca_vektorleri = vektorle(
        model_adi, [belge_metni(model_adi, p["baslik"], p["metin"]) for p in parcalar], "belge"
    )
    tablo = sorgu_vektorleri @ parca_vektorleri.T

    isabet_1 = isabet_5 = 0
    kacirilanlar = []
    for i, test in enumerate(test_seti):
        ilk_5 = ilk_5_madde(tablo[i], parcalar)
        if ilk_5[0] in test["beklenen"]:
            isabet_1 += 1
        if any(no in test["beklenen"] for no in ilk_5):
            isabet_5 += 1
        else:
            etiket = test.get("kaynak") or test["cumle"][:50]
            kacirilanlar.append((etiket, test["beklenen"], ilk_5))
    return isabet_1, isabet_5, kacirilanlar


def main():
    maddeler = json.loads(MADDELER_YOLU.read_text(encoding="utf-8"))

    sonuclar = []
    for set_adi, yol in TEST_SETLERI.items():
        tum_cumleler = json.loads(yol.read_text(encoding="utf-8"))
        # Kanunda karşılığı olmayan cümleler (beklenen: []) arama ölçümüne katılmaz.
        test_seti = [t for t in tum_cumleler if t["beklenen"]]
        n = len(test_seti)
        print(f"\n##### {set_adi}: {n} cümle "
              f"({len(tum_cumleler) - n} karşılıksız cümle bu ölçüme dahil değil) #####")

        for model_adi in MODELLER:
            for yontem in PARCALAMA_YONTEMLERI:
                i1, i5, kacirilanlar = degerlendir(model_adi, yontem, maddeler, test_seti)
                print(f"{model_adi} | {yontem}:  İsabet@1: {i1}/{n}   İsabet@5: {i5}/{n}")
                for kaynak, beklenen, ilk_5 in kacirilanlar:
                    print(f"   ✗ {kaynak}  beklenen: {beklenen}  bulunan: {ilk_5}")
                sonuclar.append((set_adi, model_adi, yontem, i1, i5, n))

    print("\n" + "=" * 70)
    print(f"{'Test seti':<12}{'Model':<24}{'Yöntem':<8}{'İsabet@1':>12}{'İsabet@5':>12}")
    for set_adi, ad, yontem, i1, i5, n in sonuclar:
        print(f"{set_adi:<12}{ad:<24}{yontem:<8}{f'{i1}/{n}':>12}{f'{i5}/{n}':>12}")

if __name__ == "__main__":
    main()