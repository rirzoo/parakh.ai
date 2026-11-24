import type { Metadata } from "next";
import { ArrowUpRight } from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { companies } from "@/lib/companies";
import { fyLabel } from "@/lib/format";
import { getFilings, type Filing } from "@/lib/manifest";

export const metadata: Metadata = { title: "Coverage" };

const docOrder = ["annual_report", "xbrl_results:standalone", "xbrl_results:consolidated"];
const docLabel: Record<string, string> = {
  annual_report: "Annual report",
  "xbrl_results:standalone": "Results · standalone",
  "xbrl_results:consolidated": "Results · consolidated",
};
const docKey = (f: Filing) => (f.statement ? `${f.docType}:${f.statement}` : f.docType);

export default async function CoveragePage() {
  const filings = await getFilings();
  const years = [...new Set(filings.map((f) => f.fiscalYear))].sort((a, b) => b - a);
  const sectors = ["IT", "Auto"] as const;

  return (
    <main className="bg-canvas text-ink">
      <div className="wrap flex flex-col gap-10 py-14 md:py-20">
        <header className="flex flex-col gap-4">
          <p className="text-eyebrow font-medium uppercase text-ink-secondary">Coverage</p>
          <h1 className="max-w-2xl text-h1 font-display">The companies parakh reads</h1>
          <p className="max-w-2xl text-body-lg font-book text-ink-secondary">
            Annual reports and audited results for {Object.keys(companies).length} NIFTY 50 companies, for{" "}
            {years.map(fyLabel).reverse().join(" and ")}, downloaded from BSE. {filings.length} filings in all.
          </p>
        </header>

        <Tabs defaultValue={String(years[0])} className="gap-8">
          <TabsList aria-label="Fiscal year" className="h-10! rounded-pill bg-primary/10 p-1">
            {years.map((y) => (
              <TabsTrigger
                key={y}
                value={String(y)}
                className="rounded-pill px-5 text-ui-sm font-ui text-ink-secondary data-[state=active]:bg-surface data-[state=active]:text-ink data-[state=active]:shadow-none"
              >
                {fyLabel(y)}
              </TabsTrigger>
            ))}
          </TabsList>

          {years.map((y) => (
            <TabsContent key={y} value={String(y)} className="flex flex-col gap-12">
              {sectors.map((sector) => (
                <section key={sector} aria-labelledby={`${sector}-${y}`} className="flex flex-col gap-5">
                  <h2 id={`${sector}-${y}`} className="text-eyebrow font-medium uppercase text-ink-secondary">
                    {sector}
                  </h2>
                  <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    {Object.entries(companies)
                      .filter(([, c]) => c.sector === sector)
                      .map(([symbol, c]) => {
                        const docs = filings
                          .filter((f) => f.symbol === symbol && f.fiscalYear === y)
                          .sort((a, b) => docOrder.indexOf(docKey(a)) - docOrder.indexOf(docKey(b)));
                        return (
                          <li key={symbol} className="flex flex-col rounded-md bg-surface p-6 ring-1 ring-border">
                            <h3 className="text-h2 font-display text-[22px]">{c.name}</h3>
                            <p className="mt-1 text-ui-sm text-ink-secondary">NSE: {symbol}</p>
                            <ul className="mt-5 flex flex-col">
                              {docs.map((f) => (
                                <li key={docKey(f)} className="border-t border-border">
                                  <a
                                    href={f.sourceUrl}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="group flex items-center justify-between gap-3 rounded-xs py-3 text-ui-sm font-ui text-ink"
                                  >
                                    {docLabel[docKey(f)]}
                                    <span className="flex items-center gap-1 text-ink-secondary group-hover:text-primary">
                                      BSE
                                      <ArrowUpRight className="size-3.5" aria-hidden="true" />
                                    </span>
                                  </a>
                                </li>
                              ))}
                            </ul>
                          </li>
                        );
                      })}
                  </ul>
                </section>
              ))}
            </TabsContent>
          ))}
        </Tabs>
      </div>
    </main>
  );
}
