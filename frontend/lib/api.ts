import type { AnalyzeResponse } from "./types";

// Address of the backend. Set NEXT_PUBLIC_API_URL in .env.local (development)
// or in the hosting settings (production).
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

// An error whose message can be shown to the user as it is.
export class AnalyzeError extends Error {}

export async function analyzeContract(text: string): Promise<AnalyzeResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
  } catch {
    throw new AnalyzeError("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.");
  }

  if (!response.ok) {
    if (response.status === 422) {
      throw new AnalyzeError("Metin çok kısa ya da çok uzun. En az 50, en fazla 25.000 karakterlik bir sözleşme metni girin.");
    }
    // The API sends user-facing Turkish messages in "detail" for 413, 429, 503 and 500.
    const body: unknown = await response.json().catch(() => null);
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new AnalyzeError(
      typeof detail === "string" ? detail : "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."
    );
  }

  return response.json();
}