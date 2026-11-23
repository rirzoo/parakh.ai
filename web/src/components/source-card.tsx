import { ArrowUpRight } from "lucide-react";
import { companies } from "@/lib/companies";
import { fyLabel } from "@/lib/format";
import type { Source } from "@/lib/types";
import { cn } from "@/lib/utils";

export function sourceTitle(s: Source): string {
  const doc = s.kind === "passage" ? "Annual report" : `XBRL results · ${s.statement}`;
  return `${companies[s.symbol]?.short ?? s.symbol} · ${fyLabel(s.fiscalYear)} · ${doc}`;
}

/** PDF viewers honour #page=N, so a passage link opens on its page. */
export function sourceHref(s: Source): string {
  return s.kind === "passage" ? `${s.url}#page=${s.page}` : s.url;
}

export function SourceCard({ source, active, anchored }: { source: Source; active?: boolean; anchored?: boolean }) {
  return (
    <article
      id={anchored ? `source-${source.id}` : undefined}
      className={cn(
        "rounded-md bg-white/[0.05] p-4 ring-1 ring-white/10 transition-shadow",
        active && "ring-2 ring-periwinkle/70",
      )}
    >
      <header className="flex items-start gap-2.5">
        <span className="flex h-5 min-w-5 items-center justify-center rounded-xs bg-periwinkle/15 px-1 text-[11px] font-medium tabular-nums text-periwinkle">
          {source.id}
        </span>
        <h3 className="text-ui-sm font-ui leading-5 text-on-dark">{sourceTitle(source)}</h3>
      </header>
      {source.kind === "passage" ? (
        <>
          <p className="mt-2 text-legal text-fog">
            Page {source.page} · {source.section}
          </p>
          <p className="mt-2 line-clamp-4 text-ui-sm leading-[1.45] text-fog">{source.quote}</p>
        </>
      ) : (
        <p className="mt-2 text-legal text-fog">
          <code>{source.concept}</code>
        </p>
      )}
      <a
        href={sourceHref(source)}
        target="_blank"
        rel="noreferrer"
        className="mt-3 inline-flex items-center gap-1 rounded-xs text-ui-sm font-ui text-periwinkle hover:underline"
      >
        {source.kind === "passage" ? `Open page ${source.page}` : "Open filing"}
        <ArrowUpRight className="size-3.5" aria-hidden="true" />
        <span className="sr-only">(opens BSE in a new tab)</span>
      </a>
    </article>
  );
}
