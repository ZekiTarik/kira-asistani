"""
Bir sözleşme maddesini, aramanın bulduğu TBK maddelerine göre yapay zekayla değerlendirir.
"""
from typing import Literal

from google.genai import types
from pydantic import BaseModel, Field

from app.gemini import METIN_MODELI, istemci, tekrar_deneyerek


class MaddeAnalizi(BaseModel):
    """Yapay zekanın döndürmesi gereken cevabın şekli."""
    risk: Literal["kirmizi", "sari", "yesil", "ilgisiz"]
    ilgili_maddeler: list[int] = Field(
        description="Değerlendirmede dayanılan TBK madde numaraları; yalnızca verilen maddelerden."
    )
    aciklama: str = Field(description="Sade Türkçe, en fazla 3 cümle.")
    oneri: str | None = Field(
        default=None,
        description="Risk kırmızı veya sarıysa kanuna uygun alternatif madde metni; değilse boş.",
    )

# Talimatı her değiştirdiğimizde bu sayıyı artırıyoruz. Böylece eski talimatla alınmış
# sonuçları yenileriyle karıştırmıyoruz.
TALIMAT_SURUMU = 2

SISTEM_TALIMATI = """Sen Türk kira hukuku konusunda dikkatli bir asistansın. Görevin, bir kira sözleşmesindeki tek bir maddeyi, sana verilen Türk Borçlar Kanunu (TBK) maddelerine göre değerlendirmek.

Kurallar:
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

def _kanun_metni(maddeler):
    """Aramanın bulduğu maddeleri, yapay zekanın okuyacağı tek bir metne dönüştürür."""
    bloklar = []
    for madde in maddeler:
        baslik = " > ".join(madde["baslik_yolu"])
        bloklar.append(f"TBK Madde {madde['madde_no']} ({baslik}):\n{madde['metin']}")
    return "\n\n".join(bloklar)


def maddeyi_analiz_et(sozlesme_maddesi, kanun_maddeleri):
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
    # Kullanıcıya asla uydurma bir kanun maddesi göstermemek için.
    verilen_numaralar = {m["madde_no"] for m in kanun_maddeleri}
    analiz.ilgili_maddeler = [no for no in analiz.ilgili_maddeler if no in verilen_numaralar]
        # Cevabı gerçekte hangi model sürümünün verdiğini de döndür (isimler başka sürüme yönlenebiliyor).
    return analiz, cevap.model_version