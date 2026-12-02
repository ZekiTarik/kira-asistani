"""
PDF'te hangi yazı boyutundan kaç harf olduğunu sayar.
Amaç: madde metninin ve dipnotların boyutunu öğrenip doğru eşiği seçmek.
Kullanım (backend klasöründeyken):  python scripts/font_boyutlari.py
"""
from collections import Counter
from pathlib import Path

import pdfplumber

PDF_YOLU = Path(__file__).resolve().parent.parent / "data" / "raw" / "tbk.pdf"

boyutlar = Counter()  # Counter: "her değerden kaç tane var" sayan bir sözlük.

with pdfplumber.open(PDF_YOLU) as pdf:
    for sayfa in pdf.pages:
        for harf in sayfa.chars:  # Sayfadaki her bir harf, boyutu ve konumuyla birlikte.
            boyutlar[round(harf["size"], 1)] += 1

# En çok kullanılan boyuttan en aza doğru yazdır.
for boyut, adet in boyutlar.most_common():
    print(f"{boyut:>5} pt : {adet:>8,} harf")