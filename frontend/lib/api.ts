import type { AnalyzeResponse, ExtractResponse } from "./types";

// Address of the backend. Set NEXT_PUBLIC_API_URL in .env.local (development)
// or in the hosting settings (production).
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

const GENERIC_ERROR = "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.";
const NETWORK_ERROR = "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.";

// Must match the backend (backend/app/extraction.py). Checked here too, so the user
// gets an answer at once instead of after an upload.
export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const SUPPORTED_FILE_TYPES = [".pdf", ".docx", ".txt"];

// Upper limit for one analysis. The backend gives each AI request 60 seconds and then tries the
// fallback model, so a normal analysis ends well before this; it only stops an endless wait.
const ANALYZE_TIMEOUT_MS = 180_000;

// The free backend sleeps after 15 idle minutes and needs about a minute to wake up. Called when
// the page opens, so the server is usually awake by the time the user has chosen a file.
// It costs nothing (no AI) and its result is not needed, so a failure is ignored.
export function wakeBackend() {
  fetch(`${API_URL}/health`, { cache: "no-store" }).catch(() => {});
}

// An error whose message can be shown to the user as it is.
export class ApiError extends Error {}

// If "detail" is not a Turkish sentence, the fallback message is shown instead.
async function errorFrom(response: Response, fallback = GENERIC_ERROR): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const detail = (body as { detail?: unknown } | null)?.detail;
  return new ApiError(typeof detail === "string" ? detail : fallback);
}

export async function analyzeContract(text: string): Promise<AnalyzeResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
      signal: AbortSignal.timeout(ANALYZE_TIMEOUT_MS), // cancels the request when the time is up
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "TimeoutError") {
      throw new ApiError("İnceleme beklenenden uzun sürdü. Lütfen birkaç dakika sonra tekrar deneyin.");
    }
    throw new ApiError(NETWORK_ERROR);
  }

  if (!response.ok) {
    // A 422 is either our Turkish message ("not a rental contract") or pydantic's length check,
    // whose "detail" is a list in technical English; for the latter we show our own sentence.
    const fallback =
      response.status === 422
        ? "Metin çok kısa ya da çok uzun. En az 50, en fazla 25.000 karakterlik bir sözleşme metni girin."
        : GENERIC_ERROR;
    throw await errorFrom(response, fallback);
  }
  return response.json();
}

// Returns an error message for a file the backend would refuse, or null if it looks fine.
export function checkFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".doc")) {
    return "Eski Word biçimi (.doc) desteklenmiyor. Dosyayı Word’de açıp .docx olarak kaydedin ya da metni kopyalayıp yapıştırın.";
  }
  if (!SUPPORTED_FILE_TYPES.some((type) => name.endsWith(type))) {
    return "Yalnızca PDF, Word (.docx) ve metin (.txt) dosyaları yüklenebilir.";
  }
  if (file.size > MAX_FILE_BYTES) {
    return "Dosya çok büyük. En fazla 5 MB’lık bir dosya yükleyin.";
  }
  return null;
}

export async function extractText(file: File): Promise<ExtractResponse> {
  const form = new FormData();
  form.append("file", file); // the field name must match the backend parameter: file

  let response: Response;
  try {
    // No Content-Type header: the browser sets multipart/form-data with the right boundary itself.
    response = await fetch(`${API_URL}/extract`, { method: "POST", body: form });
  } catch {
    throw new ApiError(NETWORK_ERROR);
  }

  if (!response.ok) {
    throw await errorFrom(response);
  }
  return response.json();
}
