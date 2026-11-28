import { ArrowRight, ArrowUpRight } from "lucide-react";
import { companies } from "@/lib/companies";
import { fyLabel } from "@/lib/format";
import type { PassageSource, Source } from "@/lib/types";
import { cn } from "@/lib/utils";

export function sourceTitle(s: Source): string {
  const doc = s.kind === "passage" ? "Annual report" : `XBRL results · ${s.statement}`;
  return `${companies[s.symbol]?.short ?? s.symbol} · ${fyLabel(s.fiscalYear)} · ${doc}`;
}

/** A passage whose page the API can render: live answers have a document id, the sample answer doesn't. */
export function viewable(s: Source): s is PassageSource & { documentId: number } {
  return s.kind === "passage" && s.documentId !== null;
}

export function SourceCard({
  source,
  active,
  anchored,
  onView,
}: {
  source: Source;
  active?: boolean;
  anchored?: boolean;
  onView?: (s: PassageSource) => void;
}) {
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
      {viewable(source) && onView ? (
        <button
          type="button"
          onClick={() => onView(source)}
          className="mt-3 inline-flex items-center gap-1 rounded-xs text-ui-sm font-ui text-periwinkle hover:underline"
        >
          Open page {source.page}
          <ArrowRight className="size-3.5" aria-hidden="true" />
        </button>
      ) : (
        <a
          href={source.url} /* a passage's ends in #page=N, which PDF viewers honour */
          target="_blank"
          rel="noreferrer"
          className="mt-3 inline-flex items-center gap-1 rounded-xs text-ui-sm font-ui text-periwinkle hover:underline"
        >
          {source.kind === "passage" ? `Open page ${source.page}` : "Open filing"}
          <ArrowUpRight className="size-3.5" aria-hidden="true" />
          <span className="sr-only">(opens BSE in a new tab)</span>
        </a>
      )}
    </article>
  );
}
