const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

/** 255324 → "2,55,324" (Indian lakh/crore grouping). */
export function formatCrore(crore: number): string {
  return inr.format(crore);
}

/** Indian fiscal years end in March and are named by that year: 2026 → "FY26". */
export function fyLabel(fiscalYear: number): string {
  return `FY${String(fiscalYear % 100).padStart(2, "0")}`;
}

/** 2026 → "Apr 2025 – Mar 2026". */
export function fyRange(fiscalYear: number): string {
  return `Apr ${fiscalYear - 1} – Mar ${fiscalYear}`;
}
