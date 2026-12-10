import type { Risk } from "./types";

// How each risk level is named and marked in the interface.
export const RISK_META: Record<Risk, { label: string; pen: string; bar: string; text: string }> = {
  red: { label: "Kanuna aykırı", pen: "pen-red", bar: "border-red-pen", text: "text-red-pen" },
  yellow: { label: "Dikkat edilmeli", pen: "pen-yellow", bar: "border-highlight", text: "text-amber-ink" },
  green: { label: "Kanuna uygun", pen: "", bar: "border-check", text: "text-check" },
  out_of_scope: { label: "Kanunda karşılığı yok", pen: "", bar: "border-rule border-dashed", text: "text-ink-soft" },
};

// Order used for the filter buttons.
export const RISK_ORDER: Risk[] = ["red", "yellow", "green", "out_of_scope"];
