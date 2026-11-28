"use client";

import { ArrowRight, ArrowUpRight } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { sourceTitle, viewable } from "@/components/source-card";
import type { PassageSource, Source } from "@/lib/types";

// The small [n] marker after a claim. Opens the quote or figure it rests on.
export function CitationChip({
  source,
  onOpen,
  onView,
}: {
  source: Source;
  onOpen?: (id: number) => void;
  onView?: (s: PassageSource) => void;
}) {
  return (
    <Popover onOpenChange={(open) => open && onOpen?.(source.id)}>
      <PopoverTrigger
        className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-px items-center justify-center rounded-xs bg-periwinkle/15 px-1 align-middle text-[11px] font-medium tabular-nums text-periwinkle transition-colors hover:bg-periwinkle/25 data-[state=open]:bg-primary data-[state=open]:text-on-primary"
        aria-label={`Source ${source.id}: ${sourceTitle(source)}`}
      >
        {source.id}
      </PopoverTrigger>
      <PopoverContent
        align="start"
        className="w-80 rounded-md border-none bg-night-raised p-5 text-on-dark ring-1 ring-white/10 shadow-[0_8px_32px_rgb(0_0_0/0.35)]"
      >
        <p className="text-eyebrow font-medium uppercase text-fog">{sourceTitle(source)}</p>
        {source.kind === "passage" ? (
          <>
            <p className="mt-1 text-ui-sm text-fog">
              Page {source.page} · {source.section}
            </p>
            <blockquote className="mt-3 border-l-2 border-periwinkle/40 pl-3 text-body text-on-dark">{source.quote}</blockquote>
          </>
        ) : (
          <p className="mt-3 text-body">
            <code className="text-ui-sm text-fog">{source.concept}</code>
          </p>
        )}
        {viewable(source) && onView ? (
          <button type="button" onClick={() => onView(source)} className="mt-4 inline-flex h-8 items-center gap-1 rounded-pill bg-white/10 px-4 text-ui-sm font-ui text-on-dark hover:bg-white/15">
            Open page {source.page}
            <ArrowRight className="size-3.5" aria-hidden="true" />
          </button>
        ) : (
          <a href={source.url} target="_blank" rel="noreferrer" className="mt-4 inline-flex h-8 items-center gap-1 rounded-pill bg-white/10 px-4 text-ui-sm font-ui text-on-dark hover:bg-white/15">
            {source.kind === "passage" ? `Open page ${source.page}` : "Open filing"}
            <ArrowUpRight className="size-3.5" aria-hidden="true" />
          </a>
        )}
      </PopoverContent>
    </Popover>
  );
}
