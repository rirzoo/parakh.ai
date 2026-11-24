import { readFile } from "node:fs/promises";
import path from "node:path";
import { cacheLife } from "next/cache";
import type { Statement } from "@/lib/types";

export type Filing = {
  symbol: string;
  fiscalYear: number;
  docType: "annual_report" | "xbrl_results";
  statement: Statement | "";
  sourceUrl: string;
};

/** Rows of data/manifest.csv. Read at build time, so the page ships as static HTML. */
export async function getFilings(): Promise<Filing[]> {
  "use cache";
  cacheLife("max");
  // ponytail: reads the repo's manifest from disk; the deployed app (Phase 8) will get this from the API instead.
  const csv = await readFile(path.join(process.cwd(), "..", "data", "manifest.csv"), "utf8");
  const [header, ...rows] = csv.trim().split("\n");
  const cols = header.split(",");
  // ponytail: plain split works because no field is quoted; switch to a CSV parser if one ever is.
  return rows.map((row) => {
    const r = Object.fromEntries(row.split(",").map((v, i) => [cols[i], v]));
    return {
      symbol: r.symbol,
      fiscalYear: Number(r.fiscal_year),
      docType: r.doc_type as Filing["docType"],
      statement: r.statement as Filing["statement"],
      sourceUrl: r.source_url,
    };
  });
}
