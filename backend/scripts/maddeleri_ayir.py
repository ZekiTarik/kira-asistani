"""
TBK metnini maddelere ayırır ve kira hükümlerini (madde 299-356) JSON dosyasına kaydeder.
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
# (\d+) → madde numarası, (.*) → aynı satırdaki metnin devamı.
MADDE_KALIBI = re.compile(r"^MADDE\s+(\d+)\s*[-–]\s*(.*)$")

# "A. Tanımı", "II. Kiraya verenin borçları", "1. Genel olarak" gibi sıralı başlıklar.
# İlk parantez → "A" / "II" / "1", ikinci parantez → başlığın kendisi.
SIRALI_BASLIK_KALIBI = re.compile(r"^([A-ZÇĞİÖŞÜ]|[IVXL]+|\d+|[a-zçğıöşü])\.\s+(.+)$")


def baslik_mi(satir, onceki_satir):
    """Bir satırın madde metni mi yoksa başlık mı olduğunu tahmin eder."""
    if len(satir) > 80:  # Başlıklar kısadır.
        return False
    if SIRALI_BASLIK_KALIBI.match(satir):  # "A. Tanımı"
        return True
    if satir.isupper():  # "DÖRDÜNCÜ BÖLÜM", "BİRİNCİ AYIRIM"
        return True
    if onceki_satir is not None and onceki_satir.isupper():
        return True  # "Kira Sözleşmesi" → büyük harfli bölüm satırının altındaki ad
    return False


def sondaki_basliklari_ayir(govde):
    """Gövdenin sonundaki başlık satırlarını keser. Bunlar BİR SONRAKİ maddeye aittir."""
    basliklar = []
    # len(govde) > 1 → "MADDE n-" satırındaki ilk metin satırına asla dokunma.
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
            paragraflar[-1] += " " + satir  # Cümle bitmemiş → önceki satıra ekle.
        else:
            paragraflar.append(satir)  # Cümle bitmiş → yeni paragraf (fıkra).
    return "\n".join(paragraflar)


def baslik_metni(basliklar):
    """Başlık satırlarından maddenin kendi başlığını alır: "A. Tanımı" → "Tanımı"."""
    for satir in reversed(basliklar):
        eslesme = SIRALI_BASLIK_KALIBI.match(satir)
        if eslesme:
                        # Sondaki dipnot rakamını sil: "Kiracının güvence vermesi2" → "Kiracının güvence vermesi"
            return re.sub(r"\d+$", "", eslesme.group(2)).strip()
    return ""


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

    # 3) Her maddenin metni, bir sonraki "MADDE" satırına kadar olan satırlardır.
    maddeler = {}
    bu_maddenin_basliklari = []
    for k, (satir_no, madde_no, ilk_satir) in enumerate(baslangiclar):
        if k + 1 < len(baslangiclar):
            bitis = baslangiclar[k + 1][0]
        else:
            bitis = len(satirlar)
        govde = [ilk_satir] + satirlar[satir_no + 1 : bitis]
        govde, sonraki_maddenin_basliklari = sondaki_basliklari_ayir(govde)

        if madde_no in maddeler:
            print(f"UYARI: MADDE {madde_no} birden fazla kez bulundu, ilki kullanıldı.")
        else:
            maddeler[madde_no] = {
                "madde_no": madde_no,
                "baslik": baslik_metni(bu_maddenin_basliklari),
                "metin": paragraflari_birlestir(govde),
            }
        bu_maddenin_basliklari = sonraki_maddenin_basliklari

    # 4) Sadece kira maddelerini al ve eksik olan var mı kontrol et.
    kira_maddeleri = []
    for no in range(ILK_MADDE, SON_MADDE + 1):
        if no not in maddeler:
            print(f"HATA: MADDE {no} bulunamadı!")
            continue
        madde = maddeler[no]
        if no >= KONUT_ILK_MADDE:
            bolum = "Konut ve çatılı işyeri kiraları"
        else:
            bolum = "Genel hükümler"
        kira_maddeleri.append({
            "madde_no": no,
            "baslik": madde["baslik"],
            "bolum": bolum,
            "metin": madde["metin"],
        })
        if not madde["baslik"]:
            print(f"UYARI: MADDE {no} için başlık bulunamadı.")

    # 5) JSON olarak kaydet. ensure_ascii=False → Türkçe karakterler olduğu gibi yazılsın.
    JSON_YOLU.write_text(
        json.dumps(kira_maddeleri, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 6) Kontrol raporu
    print(f"Kanunda bulunan toplam madde sayısı: {len(maddeler)}")
    print(f"Kaydedilen kira maddesi: {len(kira_maddeleri)} / {SON_MADDE - ILK_MADDE + 1}")
    print(f"Dosya: {JSON_YOLU}")
    for ornek_no in (299, 342):
        for madde in kira_maddeleri:
            if madde["madde_no"] == ornek_no:
                print("-" * 60)
                print(f"MADDE {ornek_no} | {madde['baslik']} | {madde['bolum']}")
                print(madde["metin"])


if __name__ == "__main__":
    main()