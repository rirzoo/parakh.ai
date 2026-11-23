import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { AnswerView } from "@/components/answer-view";
import { AskBox } from "@/components/ask-box";
import { sampleAnswer } from "@/fixtures/answer";
import { QueryBox } from "./query-box";

export const metadata: Metadata = { title: "Ask" };

const examples = [
  sampleAnswer.question,
  "Compare Maruti Suzuki and M&M consolidated profit for FY25 and FY26",
  "What supply-chain risks does Bajaj Auto disclose?",
];

export default function AskPage({ searchParams }: PageProps<"/ask">) {
  return (
    <main className="relative min-h-[70dvh] text-on-dark">
      {/* Dusk: a step lighter than the landing's night. White only appears as a faint glow inside the gradient. */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10 bg-[radial-gradient(55%_45%_at_15%_0%,rgb(82_102_235/0.24),transparent_70%),radial-gradient(40%_50%_at_100%_15%,rgb(156_180_232/0.12),transparent_70%),radial-gradient(60%_45%_at_75%_105%,rgb(255_255_255/0.09),transparent_70%),linear-gradient(180deg,var(--color-dusk),#2b2c42)]"
      />
      <div className="wrap pb-16">
        {/* The box stays pinned above the answer column, so the start of the answer is never far away. Its blurred
            backing feathers out on every side, so it reads as the page and not as a bar. */}
        <div className="sticky top-[72px] z-20 -mx-4 px-4 pt-5 pb-8 before:absolute before:inset-0 before:-z-10 before:bg-dusk/50 before:backdrop-blur-2xl before:[mask-composite:intersect] before:[mask-image:linear-gradient(to_bottom,black_60%,transparent),linear-gradient(to_right,transparent,black_24px,black_calc(100%-24px),transparent)] md:-mx-8 md:px-8 lg:mr-[336px]">
          <Suspense fallback={<AskBox />}>
            <QueryBox />
          </Suspense>
        </div>
        {/* Named in CSS so the answer fades in after the box has landed. A <ViewTransition enter> would not fire on
            a second visit: Next keeps visited pages mounted (hidden), so React sees no new content. */}
        <div style={{ viewTransitionName: "answer" }}>
          <Suspense>
            <Result searchParams={searchParams} />
          </Suspense>
        </div>
      </div>
    </main>
  );
}

async function Result({ searchParams }: { searchParams: PageProps<"/ask">["searchParams"] }) {
  const q = (await searchParams).q;
  const question = typeof q === "string" ? q.trim() : "";

  if (!question) {
    return (
      <div className="flex max-w-3xl flex-col gap-6 pt-6">
        <h1 className="text-h1 font-display">What do you want to know?</h1>
        <ul className="flex flex-wrap gap-2" aria-label="Example questions">
          {examples.map((e) => (
            <li key={e}>
              <Link
                href={{ pathname: "/ask", query: { q: e } }}
                className="flex min-h-8 items-center rounded-pill bg-white/[0.07] px-4 py-1.5 text-left text-ui-sm font-ui leading-5 text-on-dark ring-1 ring-white/10 hover:bg-white/[0.12]"
              >
                {e}
              </Link>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  // ponytail: one fixture answer until the /ask API exists (Phase 7); any other question says so instead of
  // pretending the sample answers it.
  const isSample = question === sampleAnswer.question;
  return (
    <AnswerView answer={sampleAnswer}>
      <div className="mb-2 flex flex-col gap-3">
        <h1 className="text-h2 font-display">{isSample ? question : sampleAnswer.question}</h1>
        {!isSample && (
          <p className="text-ui-sm leading-5 text-fog">
            Live answers aren&apos;t switched on yet, so this is a sample answer drawn from the filings. You asked:
            “{question}”
          </p>
        )}
      </div>
    </AnswerView>
  );
}
