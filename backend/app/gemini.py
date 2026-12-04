"""
Gemini API bağlantısı ve ortak yardımcılar.
Arama ve analiz modülleri bu dosyadaki istemciyi kullanır.
"""
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

BACKEND_KLASORU = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_KLASORU / ".env")

istemci = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Model adlarını .env'den okuyoruz; değiştirmek için koda dokunmak gerekmesin.
METIN_MODELI = os.getenv("GEMINI_METIN_MODELI", "gemini-3.6-flash")
EMBEDDING_MODELI = "gemini-embedding-2"

# Geçici hatalar: hız sınırı (429) ve sunucunun anlık yoğunluğu (503).
GECICI_HATALAR = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")


def tekrar_deneyerek(islem, deneme_sayisi=5):
    """
    Verilen işlemi çalıştırır. Geçici bir hata olursa bekleyip tekrar dener.
    Kullanım: tekrar_deneyerek(lambda: istemci.models.generate_content(...))
    """
    son_hata = None
    for deneme in range(deneme_sayisi):
        try:
            return islem()
        except Exception as hata:
            if "PerDay" in str(hata):
                # Günlük kota dolduysa beklemenin anlamı yok; hemen dur.
                raise RuntimeError(
                    "Günlük ücretsiz kota doldu; ertesi gün yenilenir. "
                    "Kaydedilen sonuçlar korunuyor, betiği sonra tekrar çalıştırabilirsin."
                ) from hata
            if any(kod in str(hata) for kod in GECICI_HATALAR):
                son_hata = hata
                bekleme = 30 * (deneme + 1)
                                # Hatanın ilk kısmını göster: 429 (hız sınırı) mı, 503 (sunucu yoğun) mu anlayalım.
                print(f"   Geçici API hatası ({str(hata)[:70]}), {bekleme} sn bekleniyor...")
                time.sleep(bekleme)
            else:
                raise
    raise RuntimeError(f"API {deneme_sayisi} denemede cevap vermedi. Son hata: {son_hata}") from son_hata