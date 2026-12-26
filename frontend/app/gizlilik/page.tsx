import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Gizlilik: Kiracı Kalkanı",
  description: "Kiracı Kalkanı'na yapıştırdığınız ya da yüklediğiniz sözleşme metnine ne olduğunu açıklar.",
};

// What happens to the user's text, step by step, in the order it happens.
const FLOW = [
  {
    title: "Dosyanız okunur, saklanmaz",
    text: "Yüklediğiniz PDF, Word veya TXT dosyası sunucunun belleğinde metne çevrilir. Dosya diske yazılmaz ve işlem bitince silinir.",
  },
  {
    title: "Kişisel bilgiler gizlenir",
    text: "Metin yapay zekâya gönderilmeden önce kimlik numaraları, IBAN, telefon ve e-posta adresleri ile “Kiraya veren:”, “Kiracı:”, “Adres:” gibi alanlara yazılmış isim ve adresler [KİŞİ_1], [ADRES_1] gibi etiketlerle değiştirilir. Rapor size gösterilirken bu bilgiler yerlerine geri konur.",
  },
  {
    title: "Gizlenmiş metin Google’a gönderilir",
    text: "Maddeleri kanunla karşılaştırmak için gizlenmiş metin Google’ın Gemini yapay zekâ servisine gönderilir. Kiracı Kalkanı Gemini’nin ücretli katmanını kullanır; Google’ın şartlarına göre bu katmanda gönderilen içerik Google ürünlerini geliştirmek için kullanılmaz, yalnızca kötüye kullanımı tespit etmek için sınırlı bir süre kayıt altında tutulur.",
  },
  {
    title: "Diske hiçbir şey yazılmaz",
    text: "Sözleşme metniniz ve raporunuz veritabanına ya da diske yazılmaz. Aynı metni tekrar incelediğinizde aynı raporu görmeniz için, kişisel bilgileri gizlenmiş rapor en fazla bir saat sunucunun belleğinde tutulur ve sonra silinir. Sunucu kayıtlarında yalnızca hata ve süre bilgileri tutulur, sözleşme metni tutulmaz.",
  },
];

export default function PrivacyPage() {
  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-6 pt-10 pb-24">
      <Link href="/" className="font-serif text-xl font-semibold tracking-tight">
        Kiracı Kalkanı
      </Link>

      <h1 className="mt-12 font-serif text-4xl font-semibold tracking-tight">Verileriniz nereye gidiyor?</h1>
      <p className="mt-6 text-lg leading-relaxed text-ink-soft">
        Kiracı Kalkanı bir teknik demodur. Aşağıda, yapıştırdığınız ya da yüklediğiniz sözleşmeye sırasıyla ne olduğunu
        anlatıyoruz.
      </p>

      <ol className="mt-10 space-y-8">
        {FLOW.map((step, i) => (
          <li key={step.title} className="grid grid-cols-[2.5rem_1fr] gap-x-4">
            <span className="font-serif text-3xl text-stamp">{i + 1}</span>
            <div>
              <h2 className="text-lg font-semibold">{step.title}</h2>
              <p className="mt-2 leading-relaxed text-ink-soft">{step.text}</p>
            </div>
          </li>
        ))}
      </ol>

      <section aria-labelledby="limits-title" className="mt-14 border-t border-rule pt-8">
        <h2 id="limits-title" className="font-serif text-2xl font-semibold tracking-tight">
          Gizlemenin sınırları
        </h2>
        <p className="mt-4 leading-relaxed text-ink-soft">
          İsimler yalnızca etiketli alanlarda yazıldıklarında tanınır. Bir maddenin içinde etiketsiz geçen bir isim ya
          da adres Google’a gidebilir. Bu yüzden gerçek kişisel bilgiler içeren bir sözleşme yüklemeyin; “Örnek analizi
          gör” düğmesini ya da bilgileri çıkarılmış bir metni kullanın.
        </p>
      </section>

      <p className="mt-14 text-sm text-ink-soft">
        Kiracı Kalkanı hukuki tavsiye değildir. Önemli kararlar için bir avukata danışın.{" "}
        <Link href="/" className="text-stamp underline underline-offset-4">
          Ana sayfaya dön
        </Link>
      </p>
    </main>
  );
}
