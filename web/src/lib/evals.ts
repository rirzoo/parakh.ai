// The eval runs from GET /evals (docs/EVALS.md's "Runs" table): every cell is the table's text.
export type Run = Record<string, string>;

/** "50% (1/2)" → 50, "18.0" → 18, "-" or "" → null. */
export function num(cell: string | undefined): number | null {
  const m = cell?.match(/^-?\d+(\.\d+)?/);
  return m ? Number(m[0]) : null;
}

/** Runs of the smoke subset that scored answers (retrieval-only runs have no accuracy), oldest first. */
export function smokeRuns(runs: Run[]): Run[] {
  return runs.filter((r) => r.subset === "smoke" && num(r.numeric) !== null);
}

// Engines keep one colour everywhere (validated as a set on the dusk surface: dataviz palette slots 1-3, dark).
export const engineColors: Record<string, string> = { rag: "#3987e5", agent: "#d95926", multi: "#199e70" };
export const engineNames: Record<string, string> = { rag: "Quick", agent: "Agent", multi: "Agent + critic" };
// (Here, not in the chart's client module: a server component importing a value from a "use client" file gets a
// reference to it, not the object.)
