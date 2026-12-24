import type { Risk } from "./types";

// How each risk level is named and marked in the interface.
// fill colors the level's share of the summary bar at the top of the report.
export const RISK_META: Record<Risk, { label: string; pen: string; bar: string; text: string; fill: string }> = {
  red: { label: "Kanuna aykırı", pen: "pen-red", bar: "border-red-pen", text: "text-red-pen", fill: "bg-red-pen" },
  yellow: {
    label: "Dikkat edilmeli",
    pen: "pen-yellow",
    bar: "border-highlight",
    text: "text-amber-ink",
    fill: "bg-highlight",
  },
  green: { label: "Kanuna uygun", pen: "", bar: "border-check", text: "text-check", fill: "bg-check" },
  out_of_scope: {
    label: "Kanunda karşılığı yok",
    pen: "",
    bar: "border-rule border-dashed",
    text: "text-ink-soft",
    fill: "bg-ink-soft/40",
  },
};

// Order used for the filter buttons and the summary bar.
export const RISK_ORDER: Risk[] = ["red", "yellow", "green", "out_of_scope"];
