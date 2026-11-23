import { CitationChip } from "@/components/citation-chip";
import { companies } from "@/lib/companies";
import { formatCrore, fyLabel, fyRange } from "@/lib/format";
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
  const th = "px-2 sm:px-3 py-3 text-left text-eyebrow font-medium uppercase text-ink-secondary whitespace-nowrap first:pl-4";
  const td = "px-2 sm:px-3 py-3 whitespace-nowrap first:pl-4";
  return (
    <div className="relative overflow-x-auto rounded-md bg-surface ring-1 ring-border">
      <table className="w-full text-body">
        <caption className="sr-only">Reported figures, in ₹ crore</caption>
        <thead>
          <tr className="border-b border-border">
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
            const source = byId.get(f.sourceId);
            return (
              <tr key={`${f.symbol}-${f.fiscalYear}-${f.item}`} className="border-b border-border last:border-0">
                <td className={`${td} text-ink`}>
                  {companies[f.symbol]?.short ?? f.symbol}
                  {/* On phones FY and statement fold under the company, so the value column stays in view. */}
                  <span className="mt-1 block text-legal whitespace-normal capitalize text-ink-secondary sm:hidden">
                    {fyLabel(f.fiscalYear)} · {f.statement}
                  </span>
                </td>
                <td className={`${td} hidden text-ink-secondary sm:table-cell`}>
                  <abbr title={fyRange(f.fiscalYear)} className="no-underline">{fyLabel(f.fiscalYear)}</abbr>
                </td>
                <td className={`${td} hidden capitalize text-ink-secondary sm:table-cell`}>{f.statement}</td>
                <td className="px-2 py-3 text-ink-secondary sm:min-w-36 sm:px-3">{f.item}</td>
                <td className={`${td} text-right tabular-nums text-ink`}>{formatCrore(f.crore)}</td>
                <td className="py-3 pr-3">{source && <CitationChip source={source} onOpen={onCite} />}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
