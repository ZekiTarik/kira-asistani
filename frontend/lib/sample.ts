import type { AnalyzeResponse } from "./types";

// A pre-computed analysis of a short sample contract (real output of POST /analyze,
// gemini-3.6-flash, 5 Dec 2026). "Örnek analizi gör" shows it instantly, without an API call,
// so visitors can see what the tool does before pasting their own contract.

export const SAMPLE_CONTRACT = "KİRA SÖZLEŞMESİ\nGENEL KOŞULLAR\n1- Kiracı, kiralananı özenle kullanmak zorundadır.\n2- Kiracı depozito olarak 6 aylık kira bedelini kiraya verene peşin öder.\n3- Kira bedeline her yıl yüzde 50 zam yapılır.\n4- Bir ayın kirası ödenmezse kalan tüm ayların kirası muaccel olur.\n5- Kiraya veren Ahmet Yılmaz (TC: 12345678901) kira bedelini TR12 0006 1005 1978 6457 8413 26 numaralı hesaba alır.";

export const SAMPLE_RESULT: AnalyzeResponse = {
  "clauses": [
    {
      "clause_id": "Genel 1",
      "text": "Kiracı, kiralananı özenle kullanmak zorundadır.",
      "risk": "green",
      "explanation": "Madde, kiracının kiralananı özenle kullanma yükümlülüğünü ifade etmektedir. Türk Borçlar Kanunu'nun 316. maddesi uyarınca kiracı kiralananı sözleşmeye uygun olarak özenle kullanmakla yükümlüdür.",
      "suggestion": null,
      "cited_articles": [
        {
          "article_no": 316,
          "title": "Özenle kullanma ve komşulara saygı gösterme borcu",
          "heading_path": [
            "Kiracının borçları",
            "Özenle kullanma ve komşulara saygı gösterme borcu"
          ],
          "text": "Kiracı, kiralananı, sözleşmeye uygun olarak özenle kullanmak ve kiralananın bulunduğu taşınmazda oturan kişiler ile komşulara gerekli saygıyı göstermekle yükümlüdür.\nKiracının bu yükümlülüğüne aykırı davranması durumunda kiraya veren, konut ve çatılı işyeri kirasında, en az otuz gün süre vererek, aykırılığın giderilmesi, aksi takdirde sözleşmeyi feshedeceği konusunda yazılı bir ihtarda bulunur. Diğer kira ilişkilerinde ise, kiraya veren, kiracıya önceden bir ihtarda bulunmaksızın, yazılı bir bildirimle sözleşmeyi hemen feshedebilir.\nKonut ve çatılı işyeri kirasında, kiracının kiralanana kasten ağır bir zarar vermesi, kiracıya verilecek sürenin yararsız olacağının anlaşılması veya kiracının bu yükümlülüğe aykırı davranışının kiraya veren veya aynı taşınmazda oturan kişiler ile komşular bakımından çekilmez olması durumlarında kiraya veren, yazılı bir bildirimle sözleşmeyi hemen feshedebilir."
        }
      ]
    },
    {
      "clause_id": "Genel 2",
      "text": "Kiracı depozito olarak 6 aylık kira bedelini kiraya verene peşin öder.",
      "risk": "red",
      "explanation": "Türk Borçlar Kanunu'nun 342. maddesine göre güvence miktarı en fazla üç aylık kira bedeli olabilir ve doğrudan kiraya verene verilemez, banka hesabına yatırılması gerekir. Maddede 6 aylık bedelin doğrudan kiraya verene peşin ödenmesi öngörüldüğünden kanuna aykırıdır.",
      "suggestion": "Kiracı, güvence (depozito) olarak en fazla 3 aylık kira bedelini, kiraya verenin onayı olmaksızın çekilmemek üzere vadeli bir banka tasarruf hesabına yatırır.",
      "cited_articles": [
        {
          "article_no": 342,
          "title": "Kiracının güvence vermesi",
          "heading_path": [
            "Kiracının güvence vermesi"
          ],
          "text": "Konut ve çatılı işyeri kiralarında sözleşmeyle kiracıya güvence verme borcu getirilmişse, bu güvence üç aylık kira bedelini aşamaz.\nGüvence olarak para veya kıymetli evrak verilmesi kararlaştırılmışsa kiracı, kiraya verenin onayı olmaksızın çekilmemek üzere, parayı vadeli bir tasarruf hesabına yatırır, kıymetli evrakı ise bir bankaya depo eder. Banka, güvenceleri ancak iki tarafın rızasıyla veya icra takibinin kesinleşmesiyle ya da kesinleşmiş mahkeme kararına dayanarak geri verebilir.\nKiraya veren, kira sözleşmesinin sona ermesini izleyen üç ay içinde kiracıya karşı kira sözleşmesiyle ilgili bir dava açtığını veya icra ya da iflas yoluyla takibe giriştiğini bankaya yazılı olarak bildirmemişse banka, kiracının istemi üzerine güvenceyi geri vermekle yükümlüdür."
        }
      ]
    },
    {
      "clause_id": "Genel 3",
      "text": "Kira bedeline her yıl yüzde 50 zam yapılır.",
      "risk": "red",
      "explanation": "Türk Borçlar Kanunu'nun 344. maddesi uyarınca yenilenen kira dönemlerinde yapılacak artış, bir önceki kira yılının TÜFE 12 aylık ortalamasını geçemez. Her yıl sabit %50 zam öngörülmesi, TÜFE ortalamasını aşma ihtimali taşıdığından kiracı aleyhine kanuna aykırıdır.",
      "suggestion": "Kira bedeline her yeni kira yılında, bir önceki kira yılında gerçekleşen tüketici fiyat endeksindeki (TÜFE) 12 aylık ortalamalara göre değişim oranını geçmemek koşuluyla artış yapılır.",
      "cited_articles": [
        {
          "article_no": 344,
          "title": "Belirlenmesi",
          "heading_path": [
            "Kira bedeli",
            "Belirlenmesi"
          ],
          "text": "Tarafların yenilenen kira dönemlerinde uygulanacak kira bedeline ilişkin anlaşmaları, bir önceki kira yılında tüketici fiyat endeksindeki oniki aylık ortalamalara göre değişim oranını geçmemek koşuluyla geçerlidir. Bu kural, bir yıldan daha uzun süreli kira sözleşmelerinde de uygulanır.\nTaraflarca bu konuda bir anlaşma yapılmamışsa, kira bedeli, bir önceki kira yılının tüketici fiyat endeksindeki oniki aylık ortalamalara göre değişim oranını geçmemek koşuluyla hâkim tarafından, kiralananın durumu göz önüne alınarak hakkaniyete göre belirlenir.\nTaraflarca bu konuda bir anlaşma yapılıp yapılmadığına bakılmaksızın, beş yıldan uzun süreli veya beş yıldan sonra yenilenen kira sözleşmelerinde ve bundan sonraki her beş yılın sonunda, yeni kira yılında uygulanacak kira bedeli, hâkim tarafından tüketici fiyat endeksindeki oniki aylık ortalamalara göre değişim oranı, kiralananın durumu ve emsal kira bedelleri göz önünde tutularak hakkaniyete uygun biçimde belirlenir. Her beş yıldan sonraki kira yılında bu biçimde belirlenen kira bedeli, önceki fıkralarda yer alan ilkelere göre değiştirilebilir.\nSözleşmede kira bedeli yabancı para olarak kararlaştırılmışsa 20/2/1930 tarihli ve 1567 sayılı Türk Parasının Kıymetini Koruma Hakkında Kanun hükümleri saklı kalmak şartıyla, beş yıl geçmedikçe kira bedelinde değişiklik yapılamaz. Ancak, bu Kanunun, “Aşırı ifa güçlüğü” başlıklı 138 inci maddesi hükmü saklıdır. Beş yıl geçtikten sonra kira bedelinin belirlenmesinde, yabancı paranın değerindeki değişiklikler de göz önünde tutularak üçüncü fıkra hükmü uygulanır."
        }
      ]
    },
    {
      "clause_id": "Genel 4",
      "text": "Bir ayın kirası ödenmezse kalan tüm ayların kirası muaccel olur.",
      "risk": "red",
      "explanation": "Türk Borçlar Kanunu'nun 346. maddesine göre, bir kira bedelinin zamanında ödenmemesi hâlinde sonraki kira bedellerinin muaccel olacağına ilişkin anlaşmalar kesin olarak geçersizdir. Bu düzenleme kiracı aleyhine yasağa aykırılık teşkil eder.",
      "suggestion": "Kiracının kira bedelini zamanında ödememesi hâlinde kanuni temerrüt hükümleri uygulanır.",
      "cited_articles": [
        {
          "article_no": 346,
          "title": "Kiracı aleyhine düzenleme yasağı",
          "heading_path": [
            "Kira bedeli",
            "Kiracı aleyhine düzenleme yasağı"
          ],
          "text": "Kiracıya, kira bedeli ve yan giderler dışında başka bir ödeme yükümlülüğü getirilemez. Özellikle, kira bedelinin zamanında ödenmemesi hâlinde ceza koşulu ödeneceğine veya sonraki kira bedellerinin muaccel olacağına ilişkin anlaşmalar geçersizdir."
        }
      ]
    },
    {
      "clause_id": "Genel 5",
      "text": "Kiraya veren Ahmet Yılmaz (TC: [TCKN]) kira bedelini [IBAN] numaralı hesaba alır.",
      "risk": "green",
      "explanation": "Kira bedelinin hangi banka hesabına ödeneceğinin ve kiraya verenin bilgilerinin belirtilmesi kanuna uygundur. Türk Borçlar Kanunu'nun 313. ve 314. maddelerine göre kiracı kira bedelini ödemekle yükümlüdür.",
      "suggestion": null,
      "cited_articles": [
        {
          "article_no": 313,
          "title": "Genel olarak",
          "heading_path": [
            "Kiracının borçları",
            "Kira bedelini ödeme borcu",
            "Genel olarak"
          ],
          "text": "Kiracı, kira bedelini ödemekle yükümlüdür."
        },
        {
          "article_no": 314,
          "title": "İfa zamanı",
          "heading_path": [
            "Kiracının borçları",
            "Kira bedelini ödeme borcu",
            "İfa zamanı"
          ],
          "text": "Kiracı, aksine sözleşme ve yerel âdet olmadıkça, kira bedelini ve gerekiyorsa yan giderleri, her ayın sonunda ve en geç kira süresinin bitiminde ödemekle yükümlüdür."
        }
      ]
    }
  ],
  "summary": {
    "red": 3,
    "yellow": 0,
    "green": 2,
    "out_of_scope": 0
  },
  "model_version": "gemini-3.6-flash",
  "fallback_used": false,
  "disclaimer": "Bu analiz yapay zeka tarafından üretilmiştir ve hukuki tavsiye değildir. Önemli kararlar için bir avukata danışın."
};