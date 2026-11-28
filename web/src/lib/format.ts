const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

/** 255324 → "2,55,324" (Indian lakh/crore grouping). */
export function formatCrore(crore: number): string {
  return inr.format(crore);
}

/** A figure's value as a reader wants it: crore for rupee amounts, "₹ 134.20 / share" for EPS, else the number. */
export function formatValue(f: { crore: number | null; value: number; unit: string }): string {
  if (f.crore !== null) return inr.format(f.crore);
  if (f.unit === "INRPerShare") return `₹ ${f.value.toFixed(2)} / share`;
  return inr.format(f.value);
}

/** Indian fiscal years end in March and are named by that year: 2026 → "FY26". */
export function fyLabel(fiscalYear: number): string {
  return `FY${String(fiscalYear % 100).padStart(2, "0")}`;
}

/** 2026 → "Apr 2025 – Mar 2026". */
export function fyRange(fiscalYear: number): string {
  return `Apr ${fiscalYear - 1} – Mar ${fiscalYear}`;
}
