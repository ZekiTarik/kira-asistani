# Deney Günlüğü

## Deney 1 — Embedding modeli ve parçalama yöntemi (3 Aralık 2026)

**Soru:** Hangi embedding modeli, sözleşme cümleleri için doğru TBK maddesini daha iyi buluyor?

**Test seti:** 23 cümle (`backend/data/test_seti.json`), 58 madde (TBK 299–356).

**Ölçüler:** İsabet@1 (doğru madde ilk sırada mı), İsabet@5 (doğru madde ilk 5'te mi).

| Model                 | Parçalama | İsabet@1 | İsabet@5  |
| --------------------- | --------- | -------- | --------- |
| multilingual-e5-small | madde     | 5/23     | 7/23      |
| multilingual-e5-base  | madde     | 8/23     | 14/23     |
| multilingual-e5-base  | fıkra     | 4/23     | 16/23     |
| bge-m3                | madde     | 8/23     | 15/23     |
| **bge-m3**            | **fıkra** | 7/23     | **17/23** |

**Bulgular:**

- Büyük modeller küçük modelden belirgin şekilde iyi.
- Fıkra fıkra parçalama, iki modelde de İsabet@5'i artırdı, İsabet@1'i düşürdü. Son sistemde ilk 5 sonuç LLM'e verileceği için İsabet@5 esas alındı.
- Kalan hataların tamamı günlük dil ile hukuk dili arasındaki farktan kaynaklanıyor
  (ör. "kalan ayların kirası peşin istenir" ↔ "muacceliyet"). Model değişikliğiyle çözülmesi beklenmiyor.

**Kısıtlar:**

- Test seti küçük; 1-2 cümlelik farklar anlamlı değil. Set genişletilecek.
- Yerel modeller (özellikle bge-m3, ~2,3 GB) ücretsiz sunucuların bellek sınırına sığmıyor.
  Üretim için API tabanlı embedding değerlendirilecek.

**Sonraki adım:** Sözleşme cümlesini aramadan önce LLM ile hukuki terimlere çevirmek.

## Deney 2 — Gemini embedding modelleri (3 Aralık 2026)

**Soru:** API tabanlı embedding modelleri, yerel modellere göre nasıl?

**Ayarlar:** 768 boyutlu vektörler. gemini-embedding-001 için RETRIEVAL_QUERY / RETRIEVAL_DOCUMENT
görev tipi, gemini-embedding-2 için `task: search result | query:` ve `title: ... | text:` biçimi.

| Model                        | Parçalama | İsabet@1  | İsabet@5  |
| ---------------------------- | --------- | --------- | --------- |
| bge-m3 (Deney 1'in en iyisi) | fıkra     | 7/23      | 17/23     |
| gemini-embedding-001         | madde     | 16/23     | 21/23     |
| gemini-embedding-001         | fıkra     | 18/23     | 22/23     |
| **gemini-embedding-2**       | madde     | **18/23** | **23/23** |
| **gemini-embedding-2**       | fıkra     | **18/23** | **23/23** |

**Bulgular:**

- gemini-embedding-2, yerel modellerin bulamadığı dil uçurumu vakalarını da çözdü
  ("peşin istenir" ↔ "muaccel", "boyatmak" ↔ "eskime").
- Model sunucusu Google'da çalıştığı için canlı ortamdaki bellek sorunu da ortadan kalkıyor.

**Kararlar:**

- Embedding modeli olarak gemini-embedding-2 seçildi.
- LLM ile sorgu yeniden yazma adımı şimdilik eklenmedi; ölçümler ihtiyaç göstermiyor.

**Kısıtlar:**

- %100 isabet, test setinin artık modelleri ayırt edemediğini gösteriyor (tavan etkisi).
- Test cümleleri kısa ve tek konulu; gerçek sözleşme maddeleri daha uzun ve karmaşık.
  Daha büyük ve gerçekçi bir test seti hazırlanacak.

## Deney 3 — Gerçek sözleşme maddeleri (3 Aralık 2026)

**Soru:** Sentetik cümlelerdeki başarı gerçek sözleşme maddelerinde de sürüyor mu?

**Test seti:** İnternette yaygın kullanılan bir matbu kira sözleşmesi formunun 29 maddesi
(`backend/data/test_seti_matbu.json`). 4 madde kanunda karşılığı olmadığı için ölçüme alınmadı.

| Test seti       | Model              | Parçalama | İsabet@1 | İsabet@5 |
| --------------- | ------------------ | --------- | -------- | -------- |
| sentetik (23)   | gemini-embedding-2 | madde     | 18/23    | 23/23    |
| sentetik (23)   | gemini-embedding-2 | fıkra     | 18/23    | 23/23    |
| matbu form (25) | gemini-embedding-2 | madde     | 20/25    | 25/25    |
| matbu form (25) | gemini-embedding-2 | fıkra     | 22/25    | 25/25    |

**Bulgular:**

- Gerçek maddeler beklenenin aksine daha kolay çıktı: matbu formlar kanun diline yakın yazılıyor.
  En zor durum, kullanıcının günlük dille yazılmış ifadeleri (sentetik set).
- Çok konulu maddelerde mevcut ölçü cömert: beklenen maddelerden herhangi birinin bulunması yeterli sayılıyor.

**Kararlar:**

- Arama yapılandırması: gemini-embedding-2, fıkra parçalama, 768 boyut.
- Arama aşaması bu kapsam için yeterli kabul edildi. Sıradaki odak: riskin LLM ile değerlendirilmesi.

## Deney 4 — LLM ile risk değerlendirmesi (4 Aralık 2026)

**Soru:** Model, sözleşme maddesinin riskli olup olmadığını doğru tespit edebiliyor mu?

**Kurulum:** Her madde için arama ilk 5 TBK maddesini buluyor; LLM bunlara dayanarak
kırmızı/sarı/yeşil/ilgisiz ve açıklama döndürüyor (yapılandırılmış JSON çıktı).
Talimat 2'de "sözleşmenin sessiz kalması risk değildir, kanun hükmü yine uygulanır" kuralı eklendi.

Karşılaştırma, flash'ın kotası dolmadan tamamladığı ilk 21 madde üzerinden:

|                      | flash, talimat 1 | flash, talimat 2 | flash-lite, talimat 2 |
| -------------------- | ---------------- | ---------------- | --------------------- |
| Riski yakalama       | 4/4              | 4/4              | 3/4                   |
| Yanlış alarm vermeme | 7/13             | 10/13            | 12/13                 |
| Kapsam dışını tanıma | 2/2              | 2/2              | 2/2                   |

flash-lite tüm 29 maddede: riski yakalama 4/5, yanlış alarm vermeme 16/17, kapsam dışı 4/4.

**Bulgular:**

- Sessizlik kuralı aynı modelde yanlış alarmları yarıya indirdi; yakalanan risklerde kayıp olmadı.
- flash-lite daha az yanlış alarm verdi ama gerçek bir riski (G18) kaçırdı. flash aynı talimatla yakaladı.
- Kaçırılan risk yanlış alarmdan daha maliyetli olduğu için analizde flash tercih edilecek.
- İki model de G9'u riskli buldu; etiket hukukçu kontrolüne gönderilecek (G11 ile birlikte).
- `gemini-3.5-flash` isteği, kota kayıtlarında `gemini-3.6-flash` olarak görünüyor. Gerçek sürüm artık kaydediliyor.

**Kısıt:** Ücretsiz katmanda flash için günlük 20 istek sınırı var; tek bir test turu (29 madde) bile bir günde bitmiyor.
