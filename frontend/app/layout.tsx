import type { Metadata } from "next";
import { Albert_Sans, Literata } from "next/font/google";
import "./globals.css";

// Literata: contract text and headings (a serif made for reading documents).
const literata = Literata({
  variable: "--font-literata",
  subsets: ["latin", "latin-ext"], // latin-ext contains the Turkish letters ğ, ş, ı, İ
  axes: ["opsz"],                  // optical sizes: finer details at large sizes
  style: ["normal", "italic"],
});

// Albert Sans: interface text (buttons, labels, notes).
const albertSans = Albert_Sans({
  variable: "--font-albert-sans",
  subsets: ["latin", "latin-ext"],
});

export const metadata: Metadata = {
  title: "Kira Asistanı: Kira sözleşmenizi kanunla karşılaştırın",
  description:
    "Kira sözleşmenizdeki maddeleri Türk Borçlar Kanunu ile karşılaştırır, kanuna aykırı olanları işaretler ve yerine ne yazılabileceğini gösterir.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="tr" className={`${literata.variable} ${albertSans.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}