"""
Gemini API bağlantısını test eder ve anahtarınla kullanılabilen modelleri listeler.
Kullanım (backend klasöründeyken):  python scripts/gemini_modelleri.py
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

BACKEND_KLASORU = Path(__file__).resolve().parent.parent

# backend/.env dosyasındaki değişkenleri okuyup ortama yükler.
# Anahtarı koda yazmak yerine böyle okumamızın sebebi: kod GitHub'a gider, .env gitmez.
load_dotenv(BACKEND_KLASORU / ".env")

anahtar = os.getenv("GEMINI_API_KEY")
if not anahtar:
    raise SystemExit("GEMINI_API_KEY bulunamadı. backend/.env dosyasını kontrol et.")

istemci = genai.Client(api_key=anahtar)

metin_modelleri = []
embedding_modelleri = []
for model in istemci.models.list():
    # Her model hangi işleri yapabildiğini söylüyor: metin üretme, embedding vb.
    yapabildikleri = getattr(model, "supported_actions", None) or []
    if "generateContent" in yapabildikleri:
        metin_modelleri.append(model.name)
    if "embedContent" in yapabildikleri:
        embedding_modelleri.append(model.name)

print("Bağlantı başarılı.\n")
print(f"Metin üretebilen modeller ({len(metin_modelleri)}):")
for ad in metin_modelleri:
    print("  ", ad)
print(f"\nEmbedding modelleri ({len(embedding_modelleri)}):")
for ad in embedding_modelleri:
    print("  ", ad)