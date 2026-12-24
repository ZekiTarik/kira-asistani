import { RISK_ORDER } from "./risk";
import type { ClauseResult, Risk } from "./types";

// The levels a reader must look at before signing.
const NEEDS_ATTENTION: Risk[] = ["red", "yellow"];

// Which levels the report shows when it first opens: only the clauses that need attention.
// A contract with none of those opens on every clause, so the page is never empty.
export function initialRisks(summary: Record<Risk, number>): Set<Risk> {
  const urgent = NEEDS_ATTENTION.filter((risk) => summary[risk] > 0);
  return new Set(urgent.length > 0 ? urgent : RISK_ORDER);
}

// The clauses of the chosen levels, in the order they appear in the contract.
export function visibleClauses(clauses: ClauseResult[], shown: Set<Risk>): ClauseResult[] {
  return clauses.filter((clause) => shown.has(clause.risk));
}

// Shows or hides one level. Returns a new set so React sees the change.
export function toggleRisk(shown: Set<Risk>, risk: Risk): Set<Risk> {
  const next = new Set(shown);
  if (next.has(risk)) next.delete(risk);
  else next.add(risk);
  return next;
}

// Red and yellow cards open with their explanation; the others show one line until tapped.
export function startsOpen(risk: Risk): boolean {
  return NEEDS_ATTENTION.includes(risk);
}
