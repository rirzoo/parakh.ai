"use client";

import { ArrowUpRight } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { sourceHref, sourceTitle } from "@/components/source-card";
import type { Source } from "@/lib/types";

// The small [n] marker after a claim. Opens the quote or figure it rests on.
export function CitationChip({ source, onOpen }: { source: Source; onOpen?: (id: number) => void }) {
  return (
    <Popover onOpenChange={(open) => open && onOpen?.(source.id)}>
      <PopoverTrigger
        className="mx-0.5 inline-flex h-5 min-w-5 -translate-y-px items-center justify-center rounded-xs bg-primary/10 px-1 align-middle text-[11px] font-medium tabular-nums text-primary transition-colors hover:bg-primary/20 data-[state=open]:bg-primary data-[state=open]:text-on-primary"
        aria-label={`Source ${source.id}: ${sourceTitle(source)}`}
      >
        {source.id}
      </PopoverTrigger>
      <PopoverContent
        align="start"
        className="w-80 rounded-md border-none p-5 shadow-[0_1px_2px_rgb(40_37_59/0.06),0_8px_24px_rgb(40_37_59/0.09)]"
      >
        <p className="text-eyebrow font-medium uppercase text-ink-secondary">{sourceTitle(source)}</p>
        {source.kind === "passage" ? (
          <>
            <p className="mt-1 text-ui-sm text-ink-secondary">
              Page {source.page} · {source.section}
            </p>
            <blockquote className="mt-3 border-l-2 border-primary/40 pl-3 text-body text-ink">{source.quote}</blockquote>
          </>
        ) : (
          <p className="mt-3 text-body text-ink">
            <code className="text-ui-sm text-ink-secondary">{source.concept}</code>
          </p>
        )}
        <a
          href={sourceHref(source)}
          target="_blank"
          rel="noreferrer"
          className="mt-4 inline-flex h-8 items-center gap-1 rounded-pill bg-primary/10 px-4 text-ui-sm font-ui text-ink hover:bg-primary/15"
        >
          {source.kind === "passage" ? `Open page ${source.page}` : "Open filing"}
          <ArrowUpRight className="size-3.5" aria-hidden="true" />
        </a>
      </PopoverContent>
    </Popover>
  );
}
