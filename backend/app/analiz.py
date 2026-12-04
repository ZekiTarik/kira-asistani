"""
Sözleşme maddelerini, aramanın bulduğu TBK maddelerine göre yapay zekayla değerlendirir.
  maddeyi_analiz_et          → tek madde, tek istek
  maddeleri_toplu_analiz_et  → birden fazla madde, tek istek (uygulamada bu kullanılacak)
"""
from typing import Literal

from google.genai import types
from pydantic import BaseModel, Field

from app.gemini import METIN_MODELI, istemci, tekrar_deneyerek


class MaddeAnalizi(BaseModel):
    """Bir sözleşme maddesi için yapay zekanın döndürmesi gereken cevabın şekli."""
    risk: Literal["kirmizi", "sari", "yesil", "ilgisiz"]
    ilgili_maddeler: list[int] = Field(
        description="Değerlendirmede dayanılan TBK madde numaraları; yalnızca verilen maddelerden."
    )
    aciklama: str = Field(description="Sade Türkçe, en fazla 3 cümle.")
    oneri: str | None = Field(
        default=None,
        description="Risk kırmızı veya sarıysa kanuna uygun alternatif madde metni; değilse boş.",
    )


class TopluMaddeAnalizi(MaddeAnalizi):
    """MaddeAnalizi'nin tüm alanları + hangi sözleşme maddesine ait olduğu."""
    madde_id: str = Field(description="Değerlendirilen sözleşme maddesinin istemde verilen kimliği.")


class TopluAnalizCevabi(BaseModel):
    analizler: list[TopluMaddeAnalizi]


# Talimatı her değiştirdiğimizde ilgili sürüm numarasını artırıyoruz.
TALIMAT_SURUMU = 2         # tek madde analizi
TOPLU_TALIMAT_SURUMU = 3   # toplu analiz

ORTAK_KURALLAR = """Kurallar:
1. YALNIZCA sana verilen kanun maddelerine dayan. Başka kanun, madde ya da içtihat uydurma; hafızandan madde numarası verme.
2. Verilen maddelerin hiçbiri sözleşme maddesinin konusunu düzenlemiyorsa riski "ilgisiz" olarak belirle.
3. Risk seviyeleri:
   - "kirmizi": Madde, verilen kanun hükümlerine açıkça aykırı, geçersiz ya da kiracı aleyhine kanunun izin vermediği bir düzenleme içeriyor.
   - "sari": Madde tamamen geçersiz değil ama belirsiz, yoruma açık ya da kısmen kanuna aykırı; dikkat edilmesi gerekiyor.
   - "yesil": Madde verilen kanun hükümlerine uygun.
   - "ilgisiz": Verilen kanun maddeleri bu konuyu düzenlemiyor.
4. Madde birden fazla konu içeriyorsa her konuyu ayrı değerlendir, riski en sorunlu konuya göre belirle ve açıklamada hangi kısmın sorunlu olduğunu söyle.
5. "aciklama": Hukuk bilmeyen birinin anlayacağı sade Türkçeyle, en fazla 3 cümle; dayandığın kanun maddesine atıf yap.
6. "oneri": Risk kırmızı veya sarıysa, maddenin kanuna uygun hale getirilmiş alternatif metnini yaz. Yeşil veya ilgisizse boş bırak.
7. Sözleşmenin bir konut kira sözleşmesi olduğunu varsay.
8. Sözleşmenin bir konuda sessiz kalması tek başına risk değildir: Kanunun kiracıya tanıdığı bir koruma sözleşmede tekrar edilmemişse kanun hükmü yine de uygulanır. Bir maddeyi ancak kanuna aykırı bir şey söylüyorsa ya da kiracının kanuni bir hakkını kaldırıyor veya kısıtlıyorsa riskli say."""

SISTEM_TALIMATI = (
    "Sen Türk kira hukuku konusunda dikkatli bir asistansın. Görevin, bir kira sözleşmesindeki "
    "tek bir maddeyi, sana verilen Türk Borçlar Kanunu (TBK) maddelerine göre değerlendirmek.\n\n"
    + ORTAK_KURALLAR
)

TOPLU_SISTEM_TALIMATI = (
    "Sen Türk kira hukuku konusunda dikkatli bir asistansın. Görevin, bir kira sözleşmesinden alınmış "
    "birden fazla maddeyi, her birine eşlik eden Türk Borçlar Kanunu (TBK) maddelerine göre değerlendirmek.\n\n"
    + ORTAK_KURALLAR
    + """
9. Her sözleşme maddesini birbirinden bağımsız değerlendir. Bir madde için yalnızca o maddenin "aday kanun maddeleri" listesindeki maddelere dayan.
10. İstemdeki her madde_id için tam olarak bir değerlendirme döndür; hiçbirini atlama.
11. Açıklamada iç işleyişten (sana hangi maddelerin verildiğinden) söz etme; doğrudan kanuna atıf yap."""
)


def _kanun_metni(maddeler):
    """Kanun maddelerini, yapay zekanın okuyacağı tek bir metne dönüştürür."""
    bloklar = []
    for madde in maddeler:
        baslik = " > ".join(madde["baslik_yolu"])
        bloklar.append(f"TBK Madde {madde['madde_no']} ({baslik}):\n{madde['metin']}")
    return "\n\n".join(bloklar)


def maddeyi_analiz_et(sozlesme_maddesi, kanun_maddeleri):
    """Tek bir maddeyi değerlendirir. Döndürür: (MaddeAnalizi, gerçek model sürümü)."""
    istem = (
        f"SÖZLEŞME MADDESİ:\n{sozlesme_maddesi}\n\n"
        f"İLGİLİ OLABİLECEK KANUN MADDELERİ:\n{_kanun_metni(kanun_maddeleri)}"
    )
    cevap = tekrar_deneyerek(lambda: istemci.models.generate_content(
        model=METIN_MODELI,
        contents=istem,
        config=types.GenerateContentConfig(
            system_instruction=SISTEM_TALIMATI,
            response_mime_type="application/json",
            response_schema=MaddeAnalizi,
        ),
    ))
    analiz = cevap.parsed or MaddeAnalizi.model_validate_json(cevap.text)

    # Doğrulama: Yapay zeka kendisine verilmeyen bir madde numarası yazdıysa onu at.
    verilen_numaralar = {m["madde_no"] for m in kanun_maddeleri}
    analiz.ilgili_maddeler = [no for no in analiz.ilgili_maddeler if no in verilen_numaralar]
    return analiz, cevap.model_version


def maddeleri_toplu_analiz_et(ogeler):
    """
    Birden fazla sözleşme maddesini tek istekte değerlendirir.
    ogeler: [{"madde_id": "Genel 1", "metin": "...", "kanun_maddeleri": [...]}, ...]
    Döndürür: ({madde_id: MaddeAnalizi}, gerçek model sürümü)
    Yapay zekanın atladığı maddeler sözlükte yer almaz; onları çağıran taraf ele alır.
    """
    # Gruptaki tüm aday kanun maddelerini bir kez yaz; aynı maddeyi tekrar tekrar yazıp istemi şişirmeyelim.
    tum_kanunlar = {}
    for oge in ogeler:
        for madde in oge["kanun_maddeleri"]:
            tum_kanunlar[madde["madde_no"]] = madde

    sozlesme_kismi = []
    for oge in ogeler:
        adaylar = ", ".join(str(m["madde_no"]) for m in oge["kanun_maddeleri"])
        sozlesme_kismi.append(
            f"[madde_id: {oge['madde_id']}]\n{oge['metin']}\nAday kanun maddeleri: {adaylar}"
        )

    istem = (
        "DEĞERLENDİRİLECEK SÖZLEŞME MADDELERİ:\n\n" + "\n\n".join(sozlesme_kismi)
        + "\n\nKANUN MADDELERİ:\n\n"
        + _kanun_metni(sorted(tum_kanunlar.values(), key=lambda m: m["madde_no"]))
    )
    cevap = tekrar_deneyerek(lambda: istemci.models.generate_content(
        model=METIN_MODELI,
        contents=istem,
        config=types.GenerateContentConfig(
            system_instruction=TOPLU_SISTEM_TALIMATI,
            response_mime_type="application/json",
            response_schema=TopluAnalizCevabi,
        ),
    ))
    toplu = cevap.parsed or TopluAnalizCevabi.model_validate_json(cevap.text)

    # Doğrulama: Her maddenin cevabında yalnızca o maddeye verilen adaylar kalsın.
    adaylar_kimlige_gore = {
        oge["madde_id"]: {m["madde_no"] for m in oge["kanun_maddeleri"]} for oge in ogeler
    }
    sonuclar = {}
    for analiz in toplu.analizler:
        if analiz.madde_id not in adaylar_kimlige_gore or analiz.madde_id in sonuclar:
            continue  # Bilinmeyen ya da tekrar eden kimlikleri yok say.
        analiz.ilgili_maddeler = [
            no for no in analiz.ilgili_maddeler if no in adaylar_kimlige_gore[analiz.madde_id]
        ]
        sonuclar[analiz.madde_id] = MaddeAnalizi(**analiz.model_dump(exclude={"madde_id"}))
    return sonuclar, cevap.model_version