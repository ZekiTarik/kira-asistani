"use client";

import { useState } from "react";

import { RISK_META, RISK_ORDER } from "@/lib/risk";
import type { AnalyzeResponse, ClauseResult, Risk } from "@/lib/types";

type Filter = Risk | "all";

export default function ContractReport({ result, isSample }: { result: AnalyzeResponse; isSample: boolean }) {
  const [filter, setFilter] = useState<Filter>("all");
  const { clauses, summary } = result;
  const visible = filter === "all" ? clauses : clauses.filter((c) => c.risk === filter);

  return (
    <section aria-labelledby="report-title" className="mt-16">
      <h2 id="report-title" className="font-serif text-3xl font-semibold tracking-tight">
        {isSample ? "Örnek sözleşmenin raporu" : "Sözleşmenizin raporu"}
      </h2>
      <p className="mt-3 max-w-2xl text-lg text-ink-soft">{summarySentence(clauses.length, summary)}</p>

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
          Kira Asistanı konut kiraları için tasarlandı. Konut ve çatılı işyerleri için ortak olan kurallar
          değerlendirildi, ancak vergi (stopaj, KDV) ve ticari hükümler bu raporun kapsamı dışında.
        </p>
      )}

      <div role="group" aria-label="Maddeleri filtrele" className="mt-6 flex flex-wrap gap-2">
        <FilterButton active={filter === "all"} onClick={() => setFilter("all")}>
          Tümü <span className="text-ink-soft">{clauses.length}</span>
        </FilterButton>
        {RISK_ORDER.filter((risk) => summary[risk] > 0).map((risk) => (
          <FilterButton key={risk} active={filter === risk} onClick={() => setFilter(risk)}>
            {RISK_META[risk].label} <span className="text-ink-soft">{summary[risk]}</span>
          </FilterButton>
        ))}
      </div>

      <ol className="mt-6 border border-rule bg-sheet">
        {visible.map((clause) => (
          <ClauseRow key={clause.clause_id} clause={clause} />
        ))}
      </ol>

      <p className="mt-4 max-w-2xl text-sm text-ink-soft">{result.disclaimer}</p>
    </section>
  );
}

function summarySentence(total: number, summary: Record<Risk, number>) {
  const parts = [`${total} madde incelendi.`];
  parts.push(
    summary.red > 0 ? `${summary.red} madde kanuna aykırı görünüyor.` : "Kanuna aykırı görünen bir madde bulunmadı.",
  );
  if (summary.yellow > 0) parts.push(`${summary.yellow} madde dikkat istiyor.`);
  return parts.join(" ");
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
  return (
    <li className="grid gap-x-10 gap-y-4 border-b border-rule px-5 py-7 last:border-b-0 sm:px-8 md:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      {/* The clause itself, marked like on paper: a pen stroke in the margin and on the text. */}
      <div className={`self-start border-l-[3px] pl-4 ${meta.bar}`}>
        <p className="text-sm text-ink-soft">{clause.clause_id}</p>
        <p
          className={`mt-1 font-serif text-[1.0625rem] leading-8 ${clause.risk === "out_of_scope" ? "text-ink-soft" : ""}`}
        >
          <span className={meta.pen}>{clause.text}</span>
        </p>
      </div>

      {/* The margin note (şerh). */}
      <aside className="md:border-l md:border-dotted md:border-rule md:pl-6">
        <p className={`text-sm font-semibold ${meta.text}`}>{meta.label}</p>
        <p className="mt-2 text-[0.9375rem] leading-relaxed">{clause.explanation}</p>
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
