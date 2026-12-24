import { describe, expect, it } from "vitest";

import { initialRisks, startsOpen, toggleRisk, visibleClauses } from "./report";
import type { ClauseResult, Risk } from "./types";

function summary(red: number, yellow: number, green: number, outOfScope: number): Record<Risk, number> {
  return { red, yellow, green, out_of_scope: outOfScope };
}

function clause(id: string, risk: Risk): ClauseResult {
  return { clause_id: id, text: "", risk, explanation: "", suggestion: null, cited_articles: [] };
}

describe("initialRisks", () => {
  it("opens on red and yellow clauses when the contract has both", () => {
    expect([...initialRisks(summary(3, 2, 20, 3))]).toEqual(["red", "yellow"]);
  });

  it("opens on yellow clauses alone when nothing is red", () => {
    expect([...initialRisks(summary(0, 3, 22, 3))]).toEqual(["yellow"]);
  });

  it("opens on every clause when nothing needs attention, so the page is never empty", () => {
    expect([...initialRisks(summary(0, 0, 13, 2))]).toEqual(["red", "yellow", "green", "out_of_scope"]);
  });
});

describe("visibleClauses", () => {
  it("keeps the contract's own order", () => {
    const clauses = [clause("Genel 1", "green"), clause("Genel 9", "red"), clause("Genel 13", "yellow")];
    const ids = visibleClauses(clauses, new Set<Risk>(["yellow", "red"])).map((c) => c.clause_id);
    expect(ids).toEqual(["Genel 9", "Genel 13"]);
  });
});

describe("toggleRisk", () => {
  it("adds and removes a level without changing the set it was given", () => {
    const shown = new Set<Risk>(["red"]);
    expect([...toggleRisk(shown, "green")]).toEqual(["red", "green"]);
    expect([...toggleRisk(shown, "red")]).toEqual([]);
    expect([...shown]).toEqual(["red"]);
  });
});

describe("startsOpen", () => {
  it("opens red and yellow clauses and keeps the rest closed", () => {
    expect(startsOpen("red")).toBe(true);
    expect(startsOpen("yellow")).toBe(true);
    expect(startsOpen("green")).toBe(false);
    expect(startsOpen("out_of_scope")).toBe(false);
  });
});
