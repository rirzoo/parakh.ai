"use client";

import { useState, type ReactNode } from "react";
import { CircleCheck, SearchX } from "lucide-react";
import { CitationChip } from "@/components/citation-chip";
import { FiguresTable } from "@/components/figures-table";
import { PageViewer } from "@/components/page-viewer";
import { SourceCard } from "@/components/source-card";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import type { Answer, PassageSource } from "@/lib/types";

const eyebrow = "text-eyebrow font-medium uppercase text-fog";

// The answer: prose with citation chips, the figures table, what wasn't found, and the sources beside it.
// `children` is the heading above the answer; it sits in the left column so the sources start level with it.
export function AnswerView({ answer, children }: { answer: Answer; children?: ReactNode }) {
  const [active, setActive] = useState<number | null>(null);
  const [viewing, setViewing] = useState<PassageSource | null>(null);
  const byId = new Map(answer.sources.map((s) => [s.id, s]));

  function cite(id: number) {
    setActive(id);
    document.getElementById(`source-${id}`)?.scrollIntoView({ block: "nearest", behavior: "smooth", container: "nearest" } as ScrollIntoViewOptions);
  }

  // Rendered twice (sidebar on desktop, sheet on mobile); only the sidebar copy carries the scroll anchors.
  const sourceList = (anchored: boolean) => (
    <div className="flex flex-col gap-3">
      {answer.sources.map((s) => (
        <SourceCard key={s.id} source={s} active={s.id === active} anchored={anchored} onView={setViewing} />
      ))}
    </div>
  );

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_320px] lg:gap-12">
      <div className="flex min-w-0 flex-col gap-10">
        <section aria-labelledby="answer-h" className="flex flex-col gap-4">
          {children}
          <p className="flex items-center gap-2 text-ui-sm text-fog">
            <CircleCheck className="size-4 text-periwinkle" aria-hidden="true" />
            Read {answer.filingsRead} filings · {answer.sources.length} sources
          </p>
          <h2 id="answer-h" className="sr-only">Answer</h2>
          <p className="max-w-[68ch] text-body-lg text-on-dark">
            {/* Split out runs like "[1][2]," or "[7, 12]." so a chip group and its punctuation never wrap apart. */}
            {answer.text.split(/((?:\[\d+(?:,\s*\d+)*\])+[.,;:]?)/).map((part, i) =>
              i % 2 ? (
                <span key={i} className="whitespace-nowrap">
                  {[...part.matchAll(/\d+/g)].map(([id], j) => {
                    const source = byId.get(Number(id));
                    return source && <CitationChip key={j} source={source} onOpen={cite} onView={setViewing} />;
                  })}
                  {part.replace(/\[[\d,\s]+\]/g, "")}
                </span>
              ) : (
                part
              ),
            )}
          </p>
        </section>

        <section aria-labelledby="figures-h" className="flex flex-col gap-4">
          <h2 id="figures-h" className={eyebrow}>Figures</h2>
          <FiguresTable figures={answer.figures} sources={answer.sources} onCite={cite} />
        </section>

        {answer.notFound.length > 0 && (
          <section aria-labelledby="nf-h" className="flex flex-col gap-4">
            <h2 id="nf-h" className={eyebrow}>Not found in the filings</h2>
            <ul className="rounded-md bg-white/[0.04] ring-1 ring-white/10">
              {answer.notFound.map((item) => (
                <li key={item} className="flex items-start gap-3 border-b border-white/10 px-4 py-3.5 last:border-0">
                  <SearchX className="mt-0.5 size-4 shrink-0 text-fog" aria-hidden="true" />
                  <span className="text-body text-on-dark">
                    {item}
                    <span className="block text-ui-sm leading-5 text-fog">
                      No passage or figure in the filings supports this, so parakh leaves it out.
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <Sheet>
          <SheetTrigger className="flex h-10 w-fit items-center rounded-pill bg-white/10 px-5 text-ui font-ui text-on-dark ring-1 ring-white/10 hover:bg-white/15 lg:hidden">
            Sources ({answer.sources.length})
          </SheetTrigger>
          <SheetContent side="bottom" className="max-h-[85dvh] overflow-y-auto rounded-t-lg border-none bg-night-raised p-4 pt-6 text-on-dark">
            <SheetTitle className={eyebrow}>Sources</SheetTitle>
            {sourceList(false)}
          </SheetContent>
        </Sheet>
      </div>

      <PageViewer source={viewing} onClose={() => setViewing(null)} />

      <aside aria-labelledby="sources-h" className="hidden lg:block">
        <div className="sticky top-[92px] flex max-h-[calc(100dvh-108px)] flex-col gap-4 -mx-1 overflow-y-auto overscroll-contain px-1 pb-2 [scrollbar-color:var(--color-slate)_transparent] [scrollbar-width:thin]">
          <h2 id="sources-h" className={eyebrow}>Sources</h2>
          {sourceList(true)}
        </div>
      </aside>
    </div>
  );
}
