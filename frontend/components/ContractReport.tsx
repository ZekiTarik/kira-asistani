"use client";

import { useState } from "react";

import CorrectionsPrint from "@/components/CorrectionsPrint";
import { correctionsFileName, initialRisks, startsOpen, toggleRisk, visibleClauses } from "@/lib/report";
import { RISK_META, RISK_ORDER } from "@/lib/risk";
import type { AnalyzeResponse, ClauseResult, Risk } from "@/lib/types";

export default function ContractReport({ result, isSample }: { result: AnalyzeResponse; isSample: boolean }) {
  const { clauses, summary } = result;
  const [shown, setShown] = useState<Set<Risk>>(() => initialRisks(summary));
  const levels = RISK_ORDER.filter((risk) => summary[risk] > 0);
  const visible = visibleClauses(clauses, shown);
  const hiddenCount = clauses.length - visible.length;
  const showingAll = levels.every((risk) => shown.has(risk));

  return (
    <section aria-labelledby="report-title" className="mt-16">
      <h2 id="report-title" className="font-serif text-3xl font-semibold tracking-tight">
        {isSample ? "Örnek sözleşmenin raporu" : "Sözleşmenizin raporu"}
      </h2>
      <p className="mt-3 max-w-2xl text-lg text-ink-soft">{summarySentence(clauses.length, summary)}</p>
      <SummaryBar summary={summary} total={clauses.length} />

      {summary.red + summary.yellow > 0 && (
        <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
          <button
            type="button"
            onClick={saveCorrections}
            className="rounded-full bg-stamp px-5 py-2.5 text-sm font-semibold text-sheet hover:bg-stamp-dark"
          >
            Düzeltme önerilerini PDF olarak kaydet
          </button>
          <p className="text-sm text-ink-soft">Açılan pencerede hedef olarak “PDF olarak kaydet”i seçin.</p>
        </div>
      )}

      {result.fallback_used && (
        <p
          role="note"
          className="mt-5 max-w-2xl border-l-[3px] border-highlight bg-sheet px-4 py-3 text-sm leading-relaxed"
        >
          <span className="font-semibold text-amber-ink">Yedek modelle hazırlandı. </span>
          Ana model yoğun olduğu için bu raporun bir kısmı daha hızlı ama daha az ayrıntılı bir modelle hazırlandı.
          Önemli bir karar vermeden önce birkaç dakika sonra tekrar incelemenizi öneririz.
        </p>
      )}

      {result.commercial_lease && (
        <p
          role="note"
          className="mt-5 max-w-2xl border-l-[3px] border-highlight bg-sheet px-4 py-3 text-sm leading-relaxed"
        >
          <span className="font-semibold text-amber-ink">İşyeri kira sözleşmesine benziyor. </span>
          Kiracı Kalkanı konut kiraları için tasarlandı. Konut ve çatılı işyerleri için ortak olan kurallar
          değerlendirildi, ancak vergi (stopaj, KDV) ve ticari hükümler bu raporun kapsamı dışında.
        </p>
      )}

      {/* Stays at the top of the screen while the reader scrolls, so the filter is always at hand. */}
      <div className="sticky top-0 z-10 -mx-2 mt-6 bg-paper/95 px-2 py-3 backdrop-blur-sm">
        <div role="group" aria-label="Gösterilecek maddeler" className="flex flex-wrap gap-2">
          <FilterButton active={showingAll} onClick={() => setShown(new Set(levels))}>
            Tümü <span className="text-ink-soft">{clauses.length}</span>
          </FilterButton>
          {levels.map((risk) => (
            <FilterButton
              key={risk}
              active={!showingAll && shown.has(risk)}
              onClick={() => setShown(showingAll ? new Set([risk]) : toggleRisk(shown, risk))}
            >
              {RISK_META[risk].label} <span className="text-ink-soft">{summary[risk]}</span>
            </FilterButton>
          ))}
        </div>
        {hiddenCount > 0 && (
          <p className="mt-2 text-sm text-ink-soft">
            {hiddenCount} madde gizli.{" "}
            <button
              type="button"
              onClick={() => setShown(new Set(levels))}
              className="text-stamp underline underline-offset-2 hover:text-stamp-dark"
            >
              Tümünü göster
            </button>
          </p>
        )}
      </div>

      {visible.length > 0 ? (
        <ol className="mt-3 border border-rule bg-sheet">
          {visible.map((clause) => (
            <ClauseRow key={clause.clause_id} clause={clause} />
          ))}
        </ol>
      ) : (
        <p className="mt-3 border border-dashed border-rule bg-sheet px-5 py-6 text-ink-soft">
          Görmek istediğiniz madde türünü yukarıdan seçin.
        </p>
      )}

      <p className="mt-4 max-w-2xl text-sm text-ink-soft">{result.disclaimer}</p>

      {summary.red + summary.yellow > 0 && <CorrectionsPrint result={result} isSample={isSample} />}
    </section>
  );
}

// Opens the browser's print window, where the reader picks "Save as PDF".
// The page title becomes the suggested file name, so it is swapped for the print and restored after.
function saveCorrections() {
  const pageTitle = document.title;
  document.title = correctionsFileName(new Date());
  window.addEventListener("afterprint", () => (document.title = pageTitle), { once: true });
  window.print();
}

function summarySentence(total: number, summary: Record<Risk, number>) {
  const parts = [`${total} madde incelendi.`];
  parts.push(
    summary.red > 0 ? `${summary.red} madde kanuna aykırı görünüyor.` : "Kanuna aykırı görünen bir madde bulunmadı.",
  );
  if (summary.yellow > 0) parts.push(`${summary.yellow} madde dikkat istiyor.`);
  return parts.join(" ");
}

// One bar split by level, so the shape of the contract is visible at a glance.
// Hidden from screen readers: the sentence above already says the same thing.
function SummaryBar({ summary, total }: { summary: Record<Risk, number>; total: number }) {
  if (total === 0) return null;
  return (
    <div aria-hidden="true" className="mt-4 flex h-2 max-w-2xl gap-0.5 overflow-hidden rounded-full">
      {RISK_ORDER.filter((risk) => summary[risk] > 0).map((risk) => (
        <span key={risk} className={RISK_META[risk].fill} style={{ width: `${(summary[risk] / total) * 100}%` }} />
      ))}
    </div>
  );
}

function FilterButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`rounded-full border px-4 py-1.5 text-sm transition-colors ${
        active ? "border-ink bg-ink text-sheet [&>span]:text-sheet/70" : "border-rule bg-sheet hover:border-ink-soft"
      }`}
    >
      {children}
    </button>
  );
}

function ClauseRow({ clause }: { clause: ClauseResult }) {
  const meta = RISK_META[clause.risk];
  const [open, setOpen] = useState(() => startsOpen(clause.risk));
  const panelId = `madde-${clause.clause_id.replace(/\s+/g, "-")}`;

  return (
    <li className="border-b border-rule last:border-b-0">
      {/* The card's header: always visible, and the button that opens or closes the card. */}
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen(!open)}
        className="flex w-full items-start gap-4 px-5 py-4 text-left hover:bg-paper/60 sm:px-8"
      >
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-baseline gap-x-3 text-sm">
            <span className="text-ink-soft">{clause.clause_id}</span>
            <span className={`font-semibold ${meta.text}`}>{meta.label}</span>
          </span>
          {!open && <span className="mt-1 block truncate font-serif text-ink-soft">{clause.text}</span>}
        </span>
        <svg
          aria-hidden="true"
          viewBox="0 0 20 20"
          className={`mt-0.5 h-5 w-5 shrink-0 text-ink-soft transition-transform ${open ? "rotate-180" : ""}`}
        >
          <path d="M5 7.5l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
      </button>

      <div
        id={panelId}
        hidden={!open}
        className="grid gap-x-10 gap-y-4 px-5 pb-7 sm:px-8 md:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]"
      >
        {/* The clause itself, marked like on paper: a pen stroke in the margin and on the text. */}
        <div className={`self-start border-l-[3px] pl-4 ${meta.bar}`}>
          <p
            className={`font-serif text-[1.0625rem] leading-8 ${clause.risk === "out_of_scope" ? "text-ink-soft" : ""}`}
          >
            <span className={meta.pen}>{clause.text}</span>
          </p>
        </div>

        {/* The margin note (şerh). */}
        <aside className="md:border-l md:border-dotted md:border-rule md:pl-6">
          <p className="text-[0.9375rem] leading-relaxed">{clause.explanation}</p>
          {clause.suggestion && <Suggestion text={clause.suggestion} />}
          {clause.cited_articles.map((article) => (
            <details key={article.article_no} className="group mt-3 text-sm">
              <summary className="cursor-pointer text-stamp hover:text-stamp-dark">
                TBK {article.article_no}: {article.title}
              </summary>
              <p className="mt-2 whitespace-pre-line border-l-2 border-rule pl-3 font-serif leading-relaxed text-ink-soft">
                {article.text}
              </p>
            </details>
          ))}
        </aside>
      </div>
    </li>
  );
}

function Suggestion({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="mt-4 bg-paper px-4 py-3">
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-sm font-semibold">Önerilen metin</p>
        <button type="button" onClick={copy} className="text-sm text-stamp hover:text-stamp-dark">
          {copied ? "Kopyalandı" : "Kopyala"}
        </button>
      </div>
      <p className="mt-1 font-serif leading-relaxed">{text}</p>
    </div>
  );
}
