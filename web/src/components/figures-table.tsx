import { CitationChip } from "@/components/citation-chip";
import { companies } from "@/lib/companies";
import { formatValue, fyLabel, fyRange } from "@/lib/format";
import type { Figure, Source } from "@/lib/types";

export function FiguresTable({
  figures,
  sources,
  onCite,
}: {
  figures: Figure[];
  sources: Source[];
  onCite?: (id: number) => void;
}) {
  const byId = new Map(sources.map((s) => [s.id, s]));
  const th = "px-2 sm:px-3 py-3 text-left text-eyebrow font-medium uppercase text-fog whitespace-nowrap first:pl-4";
  const td = "px-2 sm:px-3 py-3 whitespace-nowrap first:pl-4";
  return (
    <div className="relative overflow-x-auto rounded-md bg-white/[0.04] ring-1 ring-white/10">
      <table className="w-full text-body">
        <caption className="sr-only">Reported figures: rupee amounts in ₹ crore, per-share amounts in ₹</caption>
        <thead>
          <tr className="border-b border-white/10">
            <th scope="col" className={th}>Company</th>
            <th scope="col" className={`${th} hidden sm:table-cell`}>FY</th>
            <th scope="col" className={`${th} hidden sm:table-cell`}>Statement</th>
            <th scope="col" className={th}>Item</th>
            <th scope="col" className={`${th} text-right`}>₹ crore</th>
            <th scope="col" className={th}><span className="sr-only">Source</span></th>
          </tr>
        </thead>
        <tbody>
          {figures.map((f) => {
            const source = f.sourceId === null ? undefined : byId.get(f.sourceId);
            return (
              <tr key={`${f.symbol}-${f.fiscalYear}-${f.statement}-${f.period}-${f.item}`} className="border-b border-white/10 last:border-0">
                <td className={`${td} text-on-dark`}>
                  {companies[f.symbol]?.short ?? f.symbol}
                  {/* On phones FY and statement fold under the company, so the value column stays in view. */}
                  <span className="mt-1 block text-legal whitespace-normal capitalize text-fog sm:hidden">
                    {fyLabel(f.fiscalYear)}
                    {f.period === "quarter" && " Q4"} · {f.statement}
                  </span>
                </td>
                <td className={`${td} hidden text-fog sm:table-cell`}>
                  <abbr title={fyRange(f.fiscalYear)} className="no-underline">{fyLabel(f.fiscalYear)}</abbr>
                  {/* The results filing holds the March quarter too; a quarter's figure says so. */}
                  {f.period === "quarter" && <abbr title="January–March quarter" className="no-underline"> Q4</abbr>}
                </td>
                <td className={`${td} hidden capitalize text-fog sm:table-cell`}>{f.statement}</td>
                <td className="px-2 py-3 text-fog sm:min-w-36 sm:px-3">{f.item}</td>
                <td className={`${td} text-right tabular-nums text-on-dark`}>{formatValue(f)}</td>
                <td className="py-3 pr-3">{source && <CitationChip source={source} onOpen={onCite} />}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
