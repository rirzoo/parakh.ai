import { test } from "node:test";
import assert from "node:assert/strict";
import { formatCrore, formatValue, fyLabel, fyRange } from "./format.ts";

test("crore figures use Indian grouping", () => {
  assert.equal(formatCrore(255324), "2,55,324");
  assert.equal(formatCrore(1234567.5), "12,34,567.5");
  assert.equal(formatCrore(999), "999");
});

test("fiscal years are named by the March they end in", () => {
  assert.equal(fyLabel(2026), "FY26");
  assert.equal(fyLabel(2009), "FY09");
  assert.equal(fyRange(2026), "Apr 2025 – Mar 2026");
});

test("per-share amounts are shown per share, not in crore", () => {
  assert.equal(formatValue({ crore: 255324, value: 2.55324e12, unit: "INR" }), "2,55,324");
  assert.equal(formatValue({ crore: null, value: 134.2, unit: "INRPerShare" }), "₹ 134.20 / share");
  assert.equal(formatValue({ crore: null, value: 0.5, unit: "pure" }), "0.5");
});
