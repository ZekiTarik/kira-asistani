import type { Metadata } from "next";
import { Albert_Sans, Literata } from "next/font/google";
import "./globals.css";

// Literata: contract text and headings (a serif made for reading documents).
const literata = Literata({
  variable: "--font-literata",
  subsets: ["latin", "latin-ext"], // latin-ext contains the Turkish letters ğ, ş, ı, İ
  axes: ["opsz"], // optical sizes: finer details at large sizes
  style: ["normal", "italic"],
});

// Albert Sans: interface text (buttons, labels, notes).
const albertSans = Albert_Sans({
  variable: "--font-albert-sans",
  subsets: ["latin", "latin-ext"],
});

const TITLE = "Kiracı Kalkanı: Konut kira sözleşmenizi kanunla karşılaştırın";
const DESCRIPTION =
  "Ev kiralarken imzalayacağınız sözleşmenin maddelerini Türk Borçlar Kanunu ile karşılaştırır, kanuna aykırı olanları işaretler ve yerine ne yazılabileceğini gösterir.";

export const metadata: Metadata = {
  // Base for absolute links in the preview cards (WhatsApp, LinkedIn need full addresses).
  metadataBase: new URL("https://kira-asistani.vercel.app"),
  title: TITLE,
  description: DESCRIPTION,
  // Open Graph: the card shown when the link is shared. The image is app/opengraph-image.png.
  openGraph: {
    title: TITLE,
    description: DESCRIPTION,
    url: "/",
    siteName: "Kiracı Kalkanı",
    locale: "tr_TR",
    type: "website",
  },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="tr" className={`${literata.variable} ${albertSans.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
