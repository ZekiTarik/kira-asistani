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
