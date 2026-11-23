import { test } from "node:test";
import assert from "node:assert/strict";
import { formatCrore, fyLabel, fyRange } from "./format.ts";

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
