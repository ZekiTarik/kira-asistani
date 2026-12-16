// The shapes returned by the backend's POST /analyze endpoint.
// They mirror the pydantic models in backend/app/main.py; keep the two in sync.

export type Risk = "red" | "yellow" | "green" | "out_of_scope";

export interface CitedArticle {
  article_no: number;
  title: string;
  heading_path: string[];
  text: string;
}

export interface ClauseResult {
  clause_id: string;
  text: string;
  risk: Risk;
  explanation: string;
  suggestion: string | null;
  cited_articles: CitedArticle[];
}

export interface AnalyzeResponse {
  clauses: ClauseResult[];
  summary: Record<Risk, number>;
  model_version: string | null;
  fallback_used: boolean; // the backup model answered part of the contract
  commercial_lease: boolean; // looks like a shop or office lease: tax and commercial terms are out of scope
  disclaimer: string;
}

// Returned by POST /extract: the text read from an uploaded file.
export interface ExtractResponse {
  filename: string;
  text: string;
  clause_count: number; // counted by the backend with the same rules the analysis uses
}
