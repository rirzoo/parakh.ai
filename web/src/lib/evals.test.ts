import { test } from "node:test";
import assert from "node:assert/strict";
import { num, smokeRuns } from "./evals.ts";

test("table cells become numbers, and blanks become null", () => {
  assert.equal(num("50% (1/2)"), 50);
  assert.equal(num("18.0"), 18);
  assert.equal(num("8886"), 8886);
  assert.equal(num("-"), null);
  assert.equal(num(undefined), null);
});

test("only smoke runs that scored answers are charted", () => {
  const runs = [
    { subset: "smoke", numeric: "100% (5/5)" },
    { subset: "all", numeric: "-" },
    { subset: "smoke", numeric: "-" },
  ];
  assert.deepEqual(smokeRuns(runs), [runs[0]]);
});
