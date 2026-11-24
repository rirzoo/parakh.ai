import Link from "next/link";
import { ViewTransition } from "react";
import { AskBox } from "@/components/ask-box";

const glassPill =
  "flex h-[52px] items-center justify-center rounded-pill bg-[rgb(175_178_206/0.2)] px-6 text-ui font-ui text-on-dark ring-1 ring-[rgb(175_178_206/0.36)] transition-colors hover:bg-[rgb(175_178_206/0.28)]";

export default function Home() {
  return (
    <main className="relative flex min-h-[calc(100dvh-72px)] items-center overflow-hidden bg-night text-on-dark">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(60%_55%_at_50%_0%,rgb(82_102_235/0.35),transparent_70%),radial-gradient(40%_40%_at_85%_30%,rgb(156_180_232/0.14),transparent_70%)]"
      />
      <div className="wrap relative flex flex-col items-center gap-6 py-24 text-center">
        {/* When a question is sent, the headline rises out of view and the box glides to the top of the answer.
            The headline uses a plain CSS name, not <ViewTransition exit>: Next keeps the page it leaves mounted
            (hidden) for the back button, so React never sees it exit. */}
        <div className="flex flex-col items-center gap-6" style={{ viewTransitionName: "hero-copy" }}>
          <h1 className="max-w-3xl text-display font-display">Every number, with its source.</h1>
          <p className="max-w-xl text-body-lg font-book text-fog">
            Ask about India&apos;s listed companies. Get answers from their annual reports and exchange filings, each
            claim cited to the page it came from.
          </p>
        </div>
        <div className="mt-4 flex w-full flex-col items-stretch justify-center gap-3 sm:flex-row">
          <ViewTransition name="ask-box" share="glide" default="none">
            <AskBox />
          </ViewTransition>
          <Link href="/coverage" className={glassPill}>
            See coverage
          </Link>
        </div>
      </div>
    </main>
  );
}
