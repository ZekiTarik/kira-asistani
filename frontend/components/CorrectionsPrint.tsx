"use client";

import { createPortal } from "react-dom";

import { correctionClauses } from "@/lib/report";
import { RISK_META } from "@/lib/risk";
import type { AnalyzeResponse, Risk } from "@/lib/types";

// The colored stroke on each item's left edge; only red and yellow clauses are printed.
const LEFT_STROKE: Partial<Record<Risk, string>> = { red: "border-l-red-pen", yellow: "border-l-highlight" };

// The corrections PDF: the red and yellow clauses, each with its current and suggested wording.
// It is placed at the end of <body> and only shown when printing (see globals.css), so the
// browser's "Save as PDF" produces this page instead of the web page.
export default function CorrectionsPrint({ result, isSample }: { result: AnalyzeResponse; isSample: boolean }) {
  if (typeof document === "undefined") return null;

  const items = correctionClauses(result.clauses);
  const { summary } = result;
  const today = new Intl.DateTimeFormat("tr-TR", { dateStyle: "long" }).format(new Date());

  return createPortal(
    <div id="corrections-print" className="text-ink">
      <header className="flex items-baseline justify-between border-b-2 border-ink pb-3">
        <p className="font-serif text-xl font-semibold">Kiracı Kalkanı</p>
        <p className="text-sm text-ink-soft">{today}</p>
      </header>

      <h1 className="mt-6 font-serif text-3xl font-semibold">Düzeltme önerileri</h1>
      <p className="mt-2 leading-relaxed text-ink-soft">
        {isSample ? "Örnek sözleşme. " : ""}
        {overview(result.clauses.length, summary)} Bu maddelerin sözleşmedeki hâli ve önerilen hâli aşağıda yan yana.
      </p>

      <ol className="mt-6 space-y-4">
        {items.map((clause) => {
          const meta = RISK_META[clause.risk];
          return (
            <li
              key={clause.clause_id}
              className={`break-inside-avoid border border-l-4 border-rule p-4 ${LEFT_STROKE[clause.risk]}`}
            >
              <p className="flex gap-3 text-sm">
                <span className="font-semibold">{clause.clause_id}</span>
                <span className={`font-semibold ${meta.text}`}>{meta.label}</span>
              </p>
              <div className="mt-3 grid grid-cols-2 gap-5">
                <div>
                  <p className="text-xs font-semibold text-ink-soft">Sözleşmedeki hâli</p>
                  <p className="mt-1 font-serif text-sm leading-relaxed">{clause.text}</p>
                </div>
                <div>
                  <p className="text-xs font-semibold text-ink-soft">Önerilen hâli</p>
                  <p className="mt-1 font-serif text-sm leading-relaxed">
                    {clause.suggestion ?? "Önerilen metin yok; açıklamaya bakın."}
                  </p>
                </div>
              </div>
              <p className="mt-3 text-sm leading-relaxed">
                <span className="font-semibold">Neden: </span>
                {clause.explanation}
              </p>
              {clause.cited_articles.length > 0 && (
                <p className="mt-2 text-xs text-ink-soft">
                  Dayanak: {clause.cited_articles.map((a) => `TBK ${a.article_no} (${a.title})`).join(", ")}
                </p>
              )}
            </li>
          );
        })}
      </ol>

      <p className="mt-8 border-t border-rule pt-3 text-xs leading-relaxed text-ink-soft">
        {result.disclaimer} Kiracı Kalkanı · kira-asistani.vercel.app
      </p>
    </div>,
    document.body,
  );
}

// "28 madde incelendi: 3 madde kanuna aykırı görünüyor, 2 madde dikkat istiyor." Parts with no clauses are left out.
function overview(total: number, summary: Record<Risk, number>) {
  const parts = [];
  if (summary.red > 0) parts.push(`${summary.red} madde kanuna aykırı görünüyor`);
  if (summary.yellow > 0) parts.push(`${summary.yellow} madde dikkat istiyor`);
  return `${total} madde incelendi: ${parts.join(", ")}.`;
}
