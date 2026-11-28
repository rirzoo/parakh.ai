"use client";

import { useState } from "react";
import { ArrowUpRight, ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from "lucide-react";
import { sourceTitle } from "@/components/source-card";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import type { PassageSource } from "@/lib/types";
import { cn } from "@/lib/utils";

const control =
  "flex size-9 items-center justify-center rounded-full text-on-dark ring-1 ring-white/15 hover:bg-white/10 disabled:opacity-40 disabled:hover:bg-transparent";

/** The cited annual-report page as an image, with the quote highlighted on it. Leafing through moves page by page. */
export function PageViewer({ source, onClose }: { source: PassageSource | null; onClose: () => void }) {
  return (
    <Sheet open={source !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent
        side="right"
        className="w-full gap-0 border-none bg-night-raised p-0 text-on-dark sm:max-w-2xl [&>button]:text-on-dark"
      >
        {/* key: a new citation starts on its own page, at fit-width. */}
        {source && <Pages key={source.id} source={source} />}
      </SheetContent>
    </Sheet>
  );
}

function Pages({ source }: { source: PassageSource }) {
  const [page, setPage] = useState(source.page);
  const [zoomed, setZoomed] = useState(false);
  const [status, setStatus] = useState<"loading" | "loaded" | "missing">("loading");

  function go(to: number) {
    if (to < 1 || to === page) return;
    setPage(to);
    setStatus("loading");
  }

  // Only the cited page carries the highlight; the API finds the quote's words on it.
  const query = page === source.page ? `?${new URLSearchParams({ highlight: source.quote })}` : "";
  const src = `/api/documents/${source.documentId}/page/${page}${query}`;

  return (
    <div
      className="flex h-full flex-col outline-none"
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") go(page - 1);
        if (e.key === "ArrowRight") go(page + 1);
      }}
    >
      <header className="flex flex-col gap-1 border-b border-white/10 px-5 pt-5 pb-4 pr-12">
        <SheetTitle className="text-ui font-ui text-on-dark">{sourceTitle(source)}</SheetTitle>
        <SheetDescription className="text-ui-sm text-fog">
          {page === source.page ? `Page ${page} · ${source.section}` : `Page ${page} · cited on page ${source.page}`}
        </SheetDescription>
      </header>

      <div className="flex items-center gap-2 px-5 py-3">
        <button
          type="button"
          className={control}
          onClick={() => go(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
        >
          <ChevronLeft className="size-4" aria-hidden="true" />
        </button>
        <span className="min-w-20 text-center text-ui-sm tabular-nums text-fog" aria-live="polite">
          Page {page}
        </span>
        <button type="button" className={control} onClick={() => go(page + 1)} aria-label="Next page">
          <ChevronRight className="size-4" aria-hidden="true" />
        </button>
        {page !== source.page && (
          <button
            type="button"
            onClick={() => go(source.page)}
            className="ml-1 h-9 rounded-pill px-3 text-ui-sm font-ui text-periwinkle hover:bg-white/10"
          >
            Back to page {source.page}
          </button>
        )}
        <button
          type="button"
          className={cn(control, "ml-auto")}
          onClick={() => setZoomed((z) => !z)}
          aria-label={zoomed ? "Fit the page to the width" : "Zoom in"}
          aria-pressed={zoomed}
        >
          {zoomed ? (
            <ZoomOut className="size-4" aria-hidden="true" />
          ) : (
            <ZoomIn className="size-4" aria-hidden="true" />
          )}
        </button>
        <a
          href={source.url}
          target="_blank"
          rel="noreferrer"
          className="flex h-9 items-center gap-1 rounded-pill px-3 text-ui-sm font-ui text-on-dark ring-1 ring-white/15 hover:bg-white/10"
        >
          BSE <ArrowUpRight className="size-3.5" aria-hidden="true" />
          <span className="sr-only">(opens the PDF on BSE in a new tab)</span>
        </a>
      </div>

      <div className="relative min-h-0 flex-1 overflow-auto overscroll-contain bg-black/20 p-4">
        {status === "loading" && (
          <div
            aria-hidden="true"
            className="absolute inset-4 aspect-[1/1.414] animate-pulse rounded-xs bg-white/[0.06] motion-reduce:animate-none"
          />
        )}
        {status === "missing" ? (
          <p className="py-10 text-center text-body text-fog">This report has no page {page}.</p>
        ) : (
          /* eslint-disable-next-line @next/next/no-img-element -- a PNG the API renders per request; next/image's
             resizing would add nothing but another copy. */
          <img
            key={src}
            src={src}
            alt={`Page ${page} of the ${sourceTitle(source)}${page === source.page ? ", with the quoted words highlighted" : ""}`}
            onLoad={() => setStatus("loaded")}
            onError={() => setStatus("missing")}
            onClick={() => setZoomed((z) => !z)}
            className={cn(
              "mx-auto block max-w-none rounded-xs bg-white shadow-[0_8px_32px_rgb(0_0_0/0.35)] transition-opacity",
              zoomed ? "w-[200%] cursor-zoom-out" : "w-full cursor-zoom-in",
              status === "loading" && "opacity-0",
            )}
          />
        )}
      </div>
    </div>
  );
}
