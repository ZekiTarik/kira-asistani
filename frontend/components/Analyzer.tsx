"use client";

import { useRef, useState } from "react";

import ContractReport from "@/components/ContractReport";
import { AnalyzeError, analyzeContract } from "@/lib/api";
import { SAMPLE_CONTRACT, SAMPLE_RESULT } from "@/lib/sample";
import type { AnalyzeResponse } from "@/lib/types";

const MIN_CHARS = 50;
const MAX_CHARS = 25_000;

type Status = "idle" | "loading" | "error";

// The interactive part of the home page. The intro text and the specimen are rendered on
// the server and passed in, so only the form and the report run in the browser.
export default function Analyzer({ intro, specimen }: { intro: React.ReactNode; specimen: React.ReactNode }) {
  const [text, setText] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [isSample, setIsSample] = useState(false);
  const [reportId, setReportId] = useState(0); // a new id resets the report's filter
  const reportRef = useRef<HTMLDivElement>(null);

  function showReport(data: AnalyzeResponse, sample: boolean) {
    setResult(data);
    setIsSample(sample);
    setReportId((id) => id + 1);
    setStatus("idle");
    // Wait one frame so the report exists before scrolling to it.
    requestAnimationFrame(() => reportRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (text.trim().length < MIN_CHARS) {
      setStatus("error");
      setError(`Lütfen sözleşme metnini yapıştırın (en az ${MIN_CHARS} karakter).`);
      return;
    }
    setStatus("loading");
    setError("");
    try {
      showReport(await analyzeContract(text), false);
    } catch (err) {
      setStatus("error");
      setError(err instanceof AnalyzeError ? err.message : "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.");
    }
  }

  function showSample() {
    setText(SAMPLE_CONTRACT);
    setError("");
    showReport(SAMPLE_RESULT, true);
  }

  const loading = status === "loading";

  return (
    <>
      <div className="grid items-start gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
        <div>
          {intro}

          <form onSubmit={handleSubmit} className="mt-10">
            <label htmlFor="contract" className="text-sm font-semibold">
              Sözleşme metni
            </label>
            <textarea
              id="contract"
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={MAX_CHARS}
              rows={9}
              placeholder={"Sözleşmenin metnini buraya yapıştırın.\nNumaralı maddeler (1-, 2-, 3- …) otomatik olarak ayrılır."}
              className="mt-2 block w-full resize-y border border-rule bg-sheet px-4 py-3 font-serif text-base leading-7 placeholder:text-ink-soft/70 focus:border-stamp focus:outline-none"
              aria-describedby="privacy-note"
            />

            <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3">
              <button
                type="submit"
                disabled={loading}
                className="bg-stamp px-6 py-3 font-semibold text-sheet transition-colors hover:bg-stamp-dark disabled:cursor-wait disabled:opacity-70"
              >
                {loading ? "İnceleniyor…" : "Sözleşmeyi incele"}
              </button>
              <button
                type="button"
                onClick={showSample}
                disabled={loading}
                className="font-semibold text-stamp underline-offset-4 hover:underline"
              >
                Örnek analizi gör
              </button>
            </div>

            {/* aria-live: screen readers announce loading and error messages when they appear. */}
            <div aria-live="polite" className="mt-4 min-h-6 text-sm">
              {loading && (
                <p className="text-ink-soft">Maddeler kanunla karşılaştırılıyor. Bu işlem yarım dakika kadar sürebilir.</p>
              )}
              {status === "error" && <p className="border-l-[3px] border-red-pen pl-3 text-red-pen">{error}</p>}
            </div>

            <p id="privacy-note" className="mt-2 max-w-lg text-sm leading-relaxed text-ink-soft">
              Sözleşmeniz saklanmaz. Kimlik numarası, IBAN, telefon ve e-posta bilgileri analizden önce gizlenir.
            </p>
          </form>
        </div>

        <div className="lg:pt-4">{specimen}</div>
      </div>

      <div ref={reportRef} className="scroll-mt-8">
        {result && <ContractReport key={reportId} result={result} isSample={isSample} />}
      </div>
    </>
  );
}