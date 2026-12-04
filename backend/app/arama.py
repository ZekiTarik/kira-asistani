"""
TBK kira maddelerinde anlamsal arama.
Yapılandırma DENEYLER.md'deki ölçümlere göre seçildi: gemini-embedding-2, fıkra parçalama, 768 boyut.
"""
import json

import numpy as np
from google.genai import types

from app.gemini import BACKEND_KLASORU, EMBEDDING_MODELI, istemci, tekrar_deneyerek

MADDELER_YOLU = BACKEND_KLASORU / "data" / "tbk_kira.json"
VEKTOR_BOYUTU = 768
GRUP_BUYUKLUGU = 20
ONBELLEK_YOLU = BACKEND_KLASORU / "data" / "onbellek" / f"{EMBEDDING_MODELI}_{VEKTOR_BOYUTU}.json"


def _api_ile_vektorle(metinler):
    # gemini-embedding-2: her metin ayrı Content olmalı, yoksa tek birleşik vektör döner.
    icerik = [types.Content(parts=[types.Part(text=m)]) for m in metinler]
    cevap = tekrar_deneyerek(lambda: istemci.models.embed_content(
        model=EMBEDDING_MODELI,
        contents=icerik,
        config=types.EmbedContentConfig(output_dimensionality=VEKTOR_BOYUTU),
    ))
    return [e.values for e in cevap.embeddings]


def vektorle(metinler, gorev):
    """Metinleri vektöre çevirir; daha önce hesaplananları önbellekten okur."""
    ONBELLEK_YOLU.parent.mkdir(parents=True, exist_ok=True)
    onbellek = json.loads(ONBELLEK_YOLU.read_text(encoding="utf-8")) if ONBELLEK_YOLU.exists() else {}

    eksikler = list(dict.fromkeys(m for m in metinler if f"{gorev}|{m}" not in onbellek))
    for i in range(0, len(eksikler), GRUP_BUYUKLUGU):
        grup = eksikler[i : i + GRUP_BUYUKLUGU]
        for metin, vektor in zip(grup, _api_ile_vektorle(grup)):
            onbellek[f"{gorev}|{metin}"] = vektor
        ONBELLEK_YOLU.write_text(json.dumps(onbellek), encoding="utf-8")

    dizi = np.array([onbellek[f"{gorev}|{m}"] for m in metinler])
    return dizi / np.linalg.norm(dizi, axis=1, keepdims=True)


class KanunArama:
    """Kanun maddelerini bir kez yükleyip vektörlerini hazırlar; sonra istenen kadar arama yapar."""

    def __init__(self):
        maddeler = json.loads(MADDELER_YOLU.read_text(encoding="utf-8"))
        self.maddeler = {m["madde_no"]: m for m in maddeler}

        self.parcalar = []
        for madde in maddeler:
            baslik = " > ".join(madde["baslik_yolu"])
            for fikra in madde["metin"].split("\n"):
                self.parcalar.append({
                    "madde_no": madde["madde_no"],
                    "metin": f"title: {baslik} | text: {fikra}",
                })
        self.parca_vektorleri = vektorle([p["metin"] for p in self.parcalar], "belge")

    def _en_yakin_maddeler(self, sorgu_vektoru, kac_madde):
        """Bir sorgu vektörüne en yakın maddeleri bulur. Maddenin puanı, en iyi fıkrasının puanıdır."""
        puanlar = self.parca_vektorleri @ sorgu_vektoru
        madde_puanlari = {}
        for parca, puan in zip(self.parcalar, puanlar):
            no = parca["madde_no"]
            madde_puanlari[no] = max(puan, madde_puanlari.get(no, -1.0))
        en_iyiler = sorted(madde_puanlari, key=madde_puanlari.get, reverse=True)[:kac_madde]
        return [self.maddeler[no] for no in en_iyiler]

    def ara(self, cumle, kac_madde=5):
        """Tek bir cümleye en yakın maddeleri döndürür."""
        return self.ara_coklu([cumle], kac_madde)[0]

    def ara_coklu(self, cumleler, kac_madde=5):
        """Birden fazla cümleyi tek seferde arar; vektörler toplu hesaplanır."""
        sorgu_vektorleri = vektorle([f"task: search result | query: {c}" for c in cumleler], "sorgu")
        return [self._en_yakin_maddeler(v, kac_madde) for v in sorgu_vektorleri]