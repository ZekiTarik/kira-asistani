"""
TBK metnini maddelere ayırır ve kira hükümlerini (madde 299-356) JSON dosyasına kaydeder.
Her madde için başlık hiyerarşisini de çıkarır, örneğin:
  "Genel olarak" → ["Kiracının borçları", "Kira bedelini ... ödeme borcu", "Genel olarak"]
Kullanım (backend klasöründeyken):  python scripts/maddeleri_ayir.py
"""
import json
import re
from pathlib import Path

BACKEND_KLASORU = Path(__file__).resolve().parent.parent
TXT_YOLU = BACKEND_KLASORU / "data" / "raw" / "tbk.txt"
JSON_YOLU = BACKEND_KLASORU / "data" / "tbk_kira.json"

# Kapsam: kira sözleşmesinin genel hükümleri (299-338)
# ve konut ile çatılı işyeri kiralarına özel hükümler (339-356).
ILK_MADDE = 299
SON_MADDE = 356
KONUT_ILK_MADDE = 339

# "MADDE 299- Kira sözleşmesi..." satırlarını yakalar.
MADDE_KALIBI = re.compile(r"^MADDE\s+(\d+)\s*[-–]\s*(.*)$")

# "A. Tanımı", "II. Kiraya verenin borçları", "1. Genel olarak", "a. ..." gibi sıralı başlıklar.
# İlk parantez → işaret ("A", "II", "1", "a"), ikinci parantez → başlığın kendisi.
SIRALI_BASLIK_KALIBI = re.compile(r"^([A-ZÇĞİÖŞÜ]|[IVXL]+|\d+|[a-zçğıöşü])\.\s+(.+)$")

# Roma rakamları: I, II, III, IV, V, VI...
ROMA_RAKAMI_KALIBI = re.compile(r"^[IVX]+$")


def baslik_mi(satir, onceki_satir):
    """Bir satırın madde metni mi yoksa başlık mı olduğunu tahmin eder."""
    if len(satir) > 80:
        return False
    if SIRALI_BASLIK_KALIBI.match(satir):
        return True
    if satir.isupper():
        return True
    if onceki_satir is not None and onceki_satir.isupper():
        return True
    return False


def sondaki_basliklari_ayir(govde):
    """Gövdenin sonundaki başlık satırlarını keser. Bunlar BİR SONRAKİ maddeye aittir."""
    basliklar = []
    while len(govde) > 1:
        if baslik_mi(govde[-1], govde[-2]):
            basliklar.insert(0, govde.pop())
        else:
            break
    return govde, basliklar


def paragraflari_birlestir(satirlar):
    """PDF'in satır sonunda böldüğü cümleleri yeniden birleştirir."""
    paragraflar = []
    for satir in satirlar:
        if paragraflar and not paragraflar[-1].endswith((".", ":")):
            paragraflar[-1] += " " + satir
        else:
            paragraflar.append(satir)
    return "\n".join(paragraflar)


def baslik_temizle(metin):
    """Sondaki dipnot rakamını siler (ek güvence; dipnotlar zaten PDF aşamasında ayıklanıyor)."""
    return re.sub(r"\d+$", "", metin).strip()


def seviye_bul(isaret, onceki_seviye):
    """
    Başlığın hiyerarşideki seviyesini başındaki işarete göre bulur:
      A, B, C, Ç... → 1     I, II, III, IV... → 2
      1, 2, 3...    → 3     a, b, c...        → 4
    "I" hem harf (H'den sonra) hem Roma rakamı olabilir. Roma rakamı "I" her zaman
    harfli bir başlığın İLK alt başlığıdır, yani hemen onun arkasından gelir.
    """
    if isaret.isdigit():
        return 3
    if isaret.islower():
        return 4
    if isaret == "I":
        return 2 if onceki_seviye == 1 else 1
    if ROMA_RAKAMI_KALIBI.match(isaret):
        return 2
    return 1


def hiyerarsiyi_guncelle(hiyerarsi, baslik_satirlari):
    """
    Bir maddenin önündeki başlık satırlarını okuyup hiyerarşi sözlüğünü günceller.
    Sıralı başlık bulduysa True, hiç bulamadıysa False döndürür.
    """
    baslik_bulundu = False
    onceki_seviye = None
    for satir in baslik_satirlari:
        if satir.isupper():
            # "DÖRDÜNCÜ BÖLÜM", "BİRİNCİ AYIRIM" → yeni bölüm, numaralandırma baştan başlar.
            hiyerarsi.clear()
            onceki_seviye = None
            continue
        eslesme = SIRALI_BASLIK_KALIBI.match(satir)
        if not eslesme:
            continue  # "Kira Sözleşmesi" gibi bölüm adlarını hiyerarşiye katmıyoruz.

        seviye = seviye_bul(eslesme.group(1), onceki_seviye)
        hiyerarsi[seviye] = baslik_temizle(eslesme.group(2))
        # Bu seviyeden daha derindeki eski başlıkları sil: yeni bir dala geçtik.
        for derin_seviye in [s for s in hiyerarsi if s > seviye]:
            del hiyerarsi[derin_seviye]

        onceki_seviye = seviye
        baslik_bulundu = True
    return baslik_bulundu


def main():
    # 1) Metni satırlara böl; boş satırları ve tek başına duran sayfa numaralarını at.
    satirlar = []
    for satir in TXT_YOLU.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if satir and not satir.isdigit():
            satirlar.append(satir)

    # 2) "MADDE n-" ile başlayan satırların yerini ve numarasını bul.
    baslangiclar = []
    for i, satir in enumerate(satirlar):
        eslesme = MADDE_KALIBI.match(satir)
        if eslesme:
            baslangiclar.append((i, int(eslesme.group(1)), eslesme.group(2)))

    # 3) Maddeleri sırayla işle; başlık hiyerarşisini ilerledikçe güncelle.
    maddeler = {}
    hiyerarsi = {}
    bu_maddenin_basliklari = []
    for k, (satir_no, madde_no, ilk_satir) in enumerate(baslangiclar):
        if k + 1 < len(baslangiclar):
            bitis = baslangiclar[k + 1][0]
        else:
            bitis = len(satirlar)
        govde = [ilk_satir] + satirlar[satir_no + 1 : bitis]
        govde, sonraki_maddenin_basliklari = sondaki_basliklari_ayir(govde)

        baslik_bulundu = hiyerarsiyi_guncelle(hiyerarsi, bu_maddenin_basliklari)
        baslik_yolu = [hiyerarsi[s] for s in sorted(hiyerarsi)]

        if madde_no in maddeler:
            print(f"UYARI: MADDE {madde_no} birden fazla kez bulundu, ilki kullanıldı.")
        else:
            maddeler[madde_no] = {
                "baslik_bulundu": baslik_bulundu,
                "baslik_yolu": baslik_yolu,
                "metin": paragraflari_birlestir(govde),
            }
        bu_maddenin_basliklari = sonraki_maddenin_basliklari

    # 4) Sadece kira maddelerini al ve kontrol et.
    kira_maddeleri = []
    for no in range(ILK_MADDE, SON_MADDE + 1):
        if no not in maddeler:
            print(f"HATA: MADDE {no} bulunamadı!")
            continue
        madde = maddeler[no]
        if not madde["baslik_bulundu"]:
            print(f"UYARI: MADDE {no} için başlık bulunamadı.")
        if no >= KONUT_ILK_MADDE:
            bolum = "Konut ve çatılı işyeri kiraları"
        else:
            bolum = "Genel hükümler"
        kira_maddeleri.append({
            "madde_no": no,
            "baslik": madde["baslik_yolu"][-1] if madde["baslik_yolu"] else "",
            "baslik_yolu": madde["baslik_yolu"],
            "bolum": bolum,
            "metin": madde["metin"],
        })

    # 5) JSON olarak kaydet.
    JSON_YOLU.write_text(
        json.dumps(kira_maddeleri, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 6) Kontrol raporu: her maddenin başlık yolunu yazdır.
    print(f"Kanunda bulunan toplam madde sayısı: {len(maddeler)}")
    print(f"Kaydedilen kira maddesi: {len(kira_maddeleri)} / {SON_MADDE - ILK_MADDE + 1}")
    print(f"Dosya: {JSON_YOLU}")
    print("-" * 60)
    for madde in kira_maddeleri:
        print(f"{madde['madde_no']} | {' > '.join(madde['baslik_yolu'])}")


if __name__ == "__main__":
    main()