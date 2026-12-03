"""
Embedding ile anlamsal arama denemesi.
Kanun maddelerini vektörlere çevirir, örnek sözleşme cümlelerine en yakın maddeleri bulur.
Kullanım (backend klasöründeyken):  python scripts/arama_deneme.py
"""
import json
from pathlib import Path

from sentence_transformers import SentenceTransformer

BACKEND_KLASORU = Path(__file__).resolve().parent.parent
JSON_YOLU = BACKEND_KLASORU / "data" / "tbk_kira.json"

MODEL_ADI = "intfloat/multilingual-e5-small"

# Gerçek kira sözleşmelerinde karşılaşılabilecek maddeler ve kiracı soruları.
# Dikkat: Hiçbirinde kanundaki kelimeler ("güvence", "gereksinim" vb.) birebir geçmiyor.
ORNEK_CUMLELER = [
    "Kiracıdan 6 aylık kira tutarında depozito alınacaktır.",
    "Ev sahibi kirayı her yıl yüzde 50 artırabilir.",
    "Kira geç ödenirse kiracı her gün için ceza öder.",
    "Kiracı evi başkasına kiraya veremez.",
    "Ev sahibi oğlu evleneceği için evi boşaltmamı istiyor.",
]


def madde_metni(madde):
    """Bir maddeyi, başlık yolu ve metniyle birlikte tek bir metne çevirir."""
    baslik = " > ".join(madde["baslik_yolu"])
    # e5 modelleri aranacak belgelerin başına "passage: " yazılmasını ister.
    return f"passage: {baslik}\n{madde['metin']}"


def main():
    maddeler = json.loads(JSON_YOLU.read_text(encoding="utf-8"))
    print(f"{len(maddeler)} madde yüklendi.")
    print("Model yükleniyor (ilk çalıştırmada internetten indirilir, biraz sürebilir)...")
    model = SentenceTransformer(MODEL_ADI)

    # Her maddeyi bir sayı listesine (vektöre) çeviriyoruz.
    # normalize_embeddings=True → tüm vektörlerin uzunluğu 1 olur; karşılaştırmayı kolaylaştırır.
    madde_vektorleri = model.encode(
        [madde_metni(m) for m in maddeler], normalize_embeddings=True
    )
    print(f"Her madde {madde_vektorleri.shape[1]} sayıdan oluşan bir vektöre çevrildi.\n")

    for cumle in ORNEK_CUMLELER:
        # e5 modelleri aranan metnin başına "query: " yazılmasını ister.
        cumle_vektoru = model.encode(f"query: {cumle}", normalize_embeddings=True)

        # Benzerlik: iki vektörün ne kadar aynı yöne baktığı (kosinüs benzerliği).
        # Vektörler normalize olduğu için bu, basit bir çarpımla (@) hesaplanır.
        benzerlikler = madde_vektorleri @ cumle_vektoru

        # En yüksek benzerliğe sahip 3 maddenin sırasını bul.
        en_iyi_uc = benzerlikler.argsort()[::-1][:3]

        print(f"CÜMLE: {cumle}")
        for sira in en_iyi_uc:
            madde = maddeler[sira]
            yol = " > ".join(madde["baslik_yolu"])
            print(f"   {benzerlikler[sira]:.3f}  MADDE {madde['madde_no']} — {yol}")
        print()


if __name__ == "__main__":
    main()