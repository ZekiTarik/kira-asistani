"""
Bir kira sözleşmesinin tamamını analiz eder:
  1. Maddelere böl
  2. Her madde için ilgili kanun maddelerini bul (toplu arama)
  3. Maddeleri gruplar halinde yapay zekaya değerlendirt (toplu analiz)
  4. Yapay zekanın atladığı madde olursa onu tek başına değerlendir
"""
import re

from app.analiz import maddeleri_toplu_analiz_et, maddeyi_analiz_et
from app.maskeleme import kisisel_verileri_maskele
GRUP_BUYUKLUGU = 10  # Tek istekte değerlendirilecek madde sayısı.

# "1- ...", "1. ...", "1) ...", "Madde 1 - ..." gibi madde başlangıçları.
MADDE_BASLANGICI = re.compile(r"^\s*(?:madde\s*)?(\d+)\s*[-.)–]\s*(.*)$", re.IGNORECASE)


def maddelere_bol(metin):
    """
    Sözleşme metnini numaralı maddelere böler.
    Büyük harfli bölüm başlıkları ("GENEL KOŞULLAR") madde kimliğine eklenir: "Genel 3".
    Numaralı madde bulunamazsa paragrafları madde sayar.
    """
    maddeler = []
    bolum = ""
    for satir in metin.splitlines():
        satir = satir.strip()
        if not satir:
            continue
        eslesme = MADDE_BASLANGICI.match(satir)
        if eslesme:
            madde_id = f"{bolum} {eslesme.group(1)}".strip()
            maddeler.append({"madde_id": madde_id, "metin": eslesme.group(2)})
        elif satir.isupper() and len(satir) < 60:
            bolum = satir.split()[0].capitalize()  # "GENEL KOŞULLAR" → "Genel"
        elif maddeler:
            maddeler[-1]["metin"] += " " + satir  # Önceki maddenin devamı.

    if not maddeler:
        paragraflar = [p.strip() for p in re.split(r"\n\s*\n", metin) if p.strip()]
        maddeler = [{"madde_id": str(i), "metin": p} for i, p in enumerate(paragraflar, start=1)]
    return maddeler


def sozlesmeyi_analiz_et(metin, arama):
    """
    Döndürür: ([{"madde_id", "metin", "analiz"}, ...], gerçek model sürümü)
    arama: Önceden hazırlanmış bir KanunArama nesnesi.
    """
    metin = kisisel_verileri_maskele(metin)
    maddeler = maddelere_bol(metin)

    aday_listeleri = arama.ara_coklu([m["metin"] for m in maddeler])
    for madde, adaylar in zip(maddeler, aday_listeleri):
        madde["kanun_maddeleri"] = adaylar

    sonuclar = {}
    model_surumu = None
    for i in range(0, len(maddeler), GRUP_BUYUKLUGU):
        grup = maddeler[i : i + GRUP_BUYUKLUGU]
        grup_sonuclari, model_surumu = maddeleri_toplu_analiz_et(grup)
        sonuclar.update(grup_sonuclari)

        # Emniyet kemeri: Yapay zeka bir maddeyi atladıysa onu tek başına değerlendir.
        for madde in grup:
            if madde["madde_id"] not in sonuclar:
                print(f"   {madde['madde_id']} toplu cevapta yoktu, tek başına değerlendiriliyor...")
                analiz, model_surumu = maddeyi_analiz_et(madde["metin"], madde["kanun_maddeleri"])
                sonuclar[madde["madde_id"]] = analiz

    return (
        [{"madde_id": m["madde_id"], "metin": m["metin"], "analiz": sonuclar[m["madde_id"]]} for m in maddeler],
        model_surumu,
    )