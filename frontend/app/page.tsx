import Link from "next/link";

import Analyzer from "@/components/Analyzer";
import SpecimenSheet from "@/components/SpecimenSheet";

const GITHUB_URL = "https://github.com/ZekiTarik/kira-asistani";

// The three things the tool does, in the order it does them.
const STEPS = [
  {
    title: "Maddelere ayırır",
    text: "Yapıştırdığınız metni ya da yüklediğiniz PDF, Word veya TXT dosyasını numaralı maddelerine böler. Kimlik numarası, IBAN, telefon, e-posta ve taraf alanlarına yazılmış isim ve adresleri bu aşamada gizler; rapor size gösterilirken yerlerine geri koyar.",
  },
  {
    title: "İlgili kanun maddesini bulur",
    text: "Her madde için Türk Borçlar Kanunu’nun kira hükümleri (madde 299–356) arasından konuyu düzenleyen maddeleri bulur.",
  },
  {
    title: "Değerlendirir ve öneri yazar",
    text: "Maddeyi yalnızca bulunan kanun metnine dayanarak değerlendirir. Kanuna aykırıysa nedenini açıklar ve yerine yazılabilecek bir metin önerir.",
  },
  {
    title: "İmzalamadan önce, konut kira sözleşmenizi kanunla karşılaştırın.",
    text: "Ev kiralarken imzalayacağınız sözleşmenin maddelerini tek tek Türk Borçlar Kanunu ile karşılaştırır.Kanuna aykırı olanları işaretler, nedenini kanun maddesiyle gösterir ve yerine ne yazılabileceğini önerir.",
  },
];

export default function Home() {
  return (
    <>
      <p className="border-b border-rule bg-sheet px-6 py-2.5 text-center text-sm text-ink-soft">
        Bu bir teknik demodur. Gerçek kişisel bilgiler içeren bir sözleşme yüklemeyin; örnek analizle ya da bilgileri
        çıkarılmış bir metinle deneyin.{" "}
        <Link href="/gizlilik" className="text-stamp underline underline-offset-4">
          Verileriniz nereye gidiyor?
        </Link>
      </p>
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-6">
        <Link href="/" className="font-serif text-xl font-semibold tracking-tight">
          Kiracı Kalkanı
        </Link>
        <nav className="flex gap-6 text-sm">
          <a href="#nasil-calisir" className="hover:text-stamp">
            Nasıl çalışır
          </a>
          <a href={GITHUB_URL} className="hover:text-stamp">
            GitHub
          </a>
        </nav>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-6 pt-10 pb-24">
        <Analyzer
          intro={
            <>
              <h1 className="max-w-xl font-serif text-[clamp(2.25rem,4.2vw,3.25rem)] leading-[1.08] font-semibold tracking-tight">
                İmzalamadan önce, kira sözleşmenizi kanunla karşılaştırın.
              </h1>
              <p className="mt-6 max-w-lg text-lg leading-relaxed text-ink-soft">
                Maddeleri tek tek Türk Borçlar Kanunu ile karşılaştırır. Kanuna aykırı olanları işaretler, nedenini
                kanun maddesiyle gösterir ve yerine ne yazılabileceğini önerir.
              </p>
            </>
          }
          specimen={<SpecimenSheet />}
        />

        <section
          id="nasil-calisir"
          aria-labelledby="how-title"
          className="mt-28 scroll-mt-8 border-t border-rule pt-12"
        >
          <h2 id="how-title" className="font-serif text-3xl font-semibold tracking-tight">
            Nasıl çalışır
          </h2>
          <ol className="mt-8 grid gap-10 md:grid-cols-3">
            {STEPS.map((step, i) => (
              <li key={step.title}>
                <span className="font-serif text-4xl text-stamp">{i + 1}</span>
                <h3 className="mt-3 text-lg font-semibold">{step.title}</h3>
                <p className="mt-2 leading-relaxed text-ink-soft">{step.text}</p>
              </li>
            ))}
          </ol>
          <p className="mt-12 max-w-2xl leading-relaxed text-ink-soft">
            Kiracı Kalkanı öncelikle kiracılar için tasarlandı: imzalamadan önce hangi maddeleri sorgulamanız
            gerektiğini gösterir. Ev sahipleri de sözleşmelerinde kanunla çelişen, yani mahkemede geçersiz sayılabilecek
            bir madde olup olmadığını görmek için kullanabilir.
          </p>
          <p className="mt-4 max-w-2xl leading-relaxed text-ink-soft">
            Kanun metni Resmî Gazete’de yayımlanan haliyle{" "}
            <a href="https://www.mevzuat.gov.tr" className="text-stamp underline underline-offset-4">
              mevzuat.gov.tr
            </a>{" "}
            adresinden alınmıştır. Uyarıların altında gösterilen kanun maddeleri yapay zekâ tarafından yazılmaz, her
            zaman bu resmî metinden gösterilir.
          </p>
        </section>
      </main>

      <footer className="border-t border-rule">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap justify-between gap-4 px-6 py-8 text-sm text-ink-soft">
          <p>Kiracı Kalkanı hukuki tavsiye değildir. Önemli kararlar için bir avukata danışın.</p>
          <div className="flex gap-6">
            <Link href="/gizlilik" className="hover:text-stamp">
              Gizlilik
            </Link>
            <a href={GITHUB_URL} className="hover:text-stamp">
              Kaynak kodu GitHub’da
            </a>
          </div>
        </div>
      </footer>
    </>
  );
}
