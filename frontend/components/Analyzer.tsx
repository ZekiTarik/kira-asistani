"use client";

import { useEffect, useRef, useState } from "react";

import ContractReport from "@/components/ContractReport";

import { ApiError, SUPPORTED_FILE_TYPES, analyzeContract, checkFile, extractText, wakeBackend } from "@/lib/api";
import { SAMPLE_CONTRACT, SAMPLE_RESULT } from "@/lib/sample";
import type { AnalyzeResponse } from "@/lib/types";

const MIN_CHARS = 50;
const MAX_CHARS = 25_000;
// A normal analysis takes about 15 seconds; a longer wait usually means the server is waking up.
const SLOW_AFTER_MS = 20_000;

// reading: a file is being converted to text; loading: the contract is being analyzed.
type Status = "idle" | "reading" | "loading" | "error";

// Rough count of numbered clauses ("1- ...", "2. ...", "Madde 3) ..."), for the waiting message when
// the text was typed or pasted. It misses clauses that start mid-line, so it is shown as approximate.
function countClauses(text: string) {
  return (text.match(/^\s*(?:madde\s*)?\d+\s*[-.)–]/gim) ?? []).length;
}

function messageOf(err: unknown) {
  return err instanceof ApiError ? err.message : "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.";
}

// The interactive part of the home page. The intro text and the specimen are rendered on
// the server and passed in, so only the form and the report run in the browser.
export default function Analyzer({ intro, specimen }: { intro: React.ReactNode; specimen: React.ReactNode }) {
  const [text, setText] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [sourceFile, setSourceFile] = useState<string | null>(null); // name of the file the text came from
  const [dragging, setDragging] = useState(false);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [isSample, setIsSample] = useState(false);
  const [reportId, setReportId] = useState(0); // a new id resets the report's filter
  const [slow, setSlow] = useState(false); // the current request takes longer than usual
  const [fileClauseCount, setFileClauseCount] = useState<number | null>(null); // exact count for a file's text
  const reportRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const reading = status === "reading";
  const loading = status === "loading";
  const busy = reading || loading;
  const clauseCount = countClauses(text);

  useEffect(wakeBackend, []); // once, when the page opens

  // Shows the "server is waking up" note if a request is still running after SLOW_AFTER_MS.
  useEffect(() => {
    if (!busy) return;
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, [busy]);

  function fail(message: string) {
    setStatus("error");
    setError(message);
  }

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
      fail(`Lütfen sözleşme metnini yapıştırın ya da bir dosya yükleyin (en az ${MIN_CHARS} karakter).`);
      return;
    }
    setStatus("loading");
    setError("");
    setSlow(false);
    try {
      showReport(await analyzeContract(text), false);
    } catch (err) {
      fail(messageOf(err));
    }
  }

  // The text is only placed in the box, not analyzed: the user reviews it first.
  async function readFile(file: File) {
    const problem = checkFile(file);
    if (problem) {
      fail(problem);
      return;
    }
    setStatus("reading");
    setError("");
    setSlow(false);
    try {
      const data = await extractText(file);
      setText(data.text);
      setSourceFile(data.filename || file.name);
      setFileClauseCount(data.clause_count ?? null); // null if an older backend sent no count
      setStatus("idle");
      textareaRef.current?.focus();
    } catch (err) {
      fail(messageOf(err));
    }
  }

  function handleFileChosen(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so choosing the same file again still triggers a change
    if (file) readFile(file);
  }

  function handleDragOver(event: React.DragEvent) {
    event.preventDefault(); // without this the browser opens the file instead of dropping it here
    if (event.dataTransfer.types.includes("Files")) setDragging(true);
  }

  function handleDragLeave(event: React.DragEvent) {
    // Ignore leaving the textarea for a child of the same drop area.
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
  }

  function handleDrop(event: React.DragEvent) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files[0];
    if (file && !busy) readFile(file);
  }

  function showSample() {
    setText(SAMPLE_CONTRACT);
    setSourceFile(null);
    setFileClauseCount(null);
    setError("");
    showReport(SAMPLE_RESULT, true);
  }

  return (
    <>
      <div className="grid items-start gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
        <div>
          {intro}

          <form onSubmit={handleSubmit} className="mt-10">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <label htmlFor="contract" className="text-sm font-semibold">
                Sözleşme metni
              </label>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={busy}
                className="text-sm font-semibold text-stamp underline-offset-4 hover:underline disabled:cursor-wait disabled:opacity-70"
              >
                {reading ? "Dosya okunuyor…" : "Dosyadan yükle"}
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept={SUPPORTED_FILE_TYPES.join(",")}
                onChange={handleFileChosen}
                className="hidden"
                tabIndex={-1}
                aria-hidden="true"
              />
            </div>

            <div
              className="relative mt-2"
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
            >
              <textarea
                ref={textareaRef}
                id="contract"
                value={text}
                onChange={(e) => {
                  setText(e.target.value);
                  setFileClauseCount(null); // the text changed, so the file's count may no longer be right
                  if (!e.target.value) setSourceFile(null); // the box was cleared: the file note no longer applies
                }}
                maxLength={MAX_CHARS}
                rows={9}
                placeholder={
                  "Sözleşmenin metnini buraya yapıştırın ya da PDF, Word veya TXT dosyasını bu alana sürükleyin.\n" +
                  "Numaralı maddeler (1-, 2-, 3- …) otomatik olarak ayrılır."
                }
                className="block w-full resize-y border border-rule bg-sheet px-4 py-3 font-serif text-base leading-7 placeholder:text-ink-soft/70 focus:border-stamp focus:outline-none"
                aria-describedby="privacy-note"
              />
              {dragging && (
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center border-2 border-dashed border-stamp bg-sheet/95">
                  <p className="font-serif text-lg text-stamp">Dosyayı bırakın, metni buraya aktaralım.</p>
                </div>
              )}
            </div>

            {sourceFile && (
              <p className="mt-2 text-sm text-ink-soft">
                Metin <span className="font-semibold text-ink">{sourceFile}</span> dosyasından alındı. Kontrol edip
                incelemeye gönderin.
              </p>
            )}

            <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3">
              <button
                type="submit"
                disabled={busy}
                className="bg-stamp px-6 py-3 font-semibold text-sheet transition-colors hover:bg-stamp-dark disabled:cursor-wait disabled:opacity-70"
              >
                {loading ? "İnceleniyor…" : "Sözleşmeyi incele"}
              </button>
              <button
                type="button"
                onClick={showSample}
                disabled={busy}
                className="font-semibold text-stamp underline-offset-4 hover:underline"
              >
                Örnek analizi gör
              </button>
            </div>

            {/* aria-live: screen readers announce loading and error messages when they appear. */}
            <div aria-live="polite" className="mt-4 min-h-6 text-sm">
              {reading && <p className="text-ink-soft">Dosyadaki metin okunuyor…</p>}
              {loading && (
                <p className="text-ink-soft">
                  {fileClauseCount !== null
                    ? `${fileClauseCount} madde`
                    : clauseCount > 0
                      ? `Yaklaşık ${clauseCount} madde`
                      : "Maddeler"}{" "}
                  kanunla karşılaştırılıyor. Bu işlem 1–2 dakika sürebilir.
                </p>
              )}
              {busy && slow && (
                <p className="mt-1 text-ink-soft">
                  Beklenenden uzun sürüyor: sunucu uyku modundan çıkıyor olabilir, bu bir dakika kadar sürebilir. Lütfen
                  sayfayı kapatmayın.
                </p>
              )}
              {status === "error" && <p className="border-l-[3px] border-red-pen pl-3 text-red-pen">{error}</p>}
            </div>

            <p id="privacy-note" className="mt-2 max-w-lg text-sm leading-relaxed text-ink-soft">
              Yüklediğiniz dosya ve sözleşme metni diske kaydedilmez. Kimlik numarası, IBAN, telefon, e-posta ve taraf
              alanlarındaki isim ve adresler yapay zekâya gönderilmeden önce gizlenir.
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
