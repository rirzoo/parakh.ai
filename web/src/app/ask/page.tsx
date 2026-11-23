import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { AnswerView } from "@/components/answer-view";
import { AskBox } from "@/components/ask-box";
import { sampleAnswer } from "@/fixtures/answer";

export const metadata: Metadata = { title: "Ask" };

const examples = [
  sampleAnswer.question,
  "Compare Maruti Suzuki and M&M consolidated profit for FY25 and FY26",
  "What supply-chain risks does Bajaj Auto disclose?",
];

export default function AskPage({ searchParams }: PageProps<"/ask">) {
  return (
    <main className="min-h-[70dvh] bg-canvas text-ink">
      <div className="wrap py-10 md:py-14">
        {/* The query lives in the URL, which is only known at request time, so it renders inside Suspense. */}
        <Suspense fallback={<AskBox className="max-w-3xl" />}>
          <Result searchParams={searchParams} />
        </Suspense>
      </div>
    </main>
  );
}

async function Result({ searchParams }: { searchParams: PageProps<"/ask">["searchParams"] }) {
  const q = (await searchParams).q;
  const question = typeof q === "string" ? q.trim() : "";

  if (!question) {
    return (
      <div className="mx-auto flex max-w-3xl flex-col items-center gap-8 py-16 text-center md:py-24">
        <h1 className="text-h1 font-display">What do you want to know?</h1>
        <p className="max-w-xl text-body-lg font-book text-ink-secondary">
          Ask about any company parakh covers. Every figure in the answer links to the filing it came from.
        </p>
        <AskBox />
        <ul className="flex flex-wrap justify-center gap-2" aria-label="Example questions">
          {examples.map((e) => (
            <li key={e}>
              <Link
                href={{ pathname: "/ask", query: { q: e } }}
                className="flex min-h-8 items-center rounded-pill bg-primary/10 px-4 py-1.5 text-left text-ui-sm font-ui leading-5 text-ink hover:bg-primary/15"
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
    <div className="flex flex-col gap-10">
      <div className="flex max-w-3xl flex-col gap-5">
        <AskBox defaultValue={question} />
        <h1 className="text-h2 font-display">{isSample ? question : sampleAnswer.question}</h1>
        {!isSample && (
          <p className="-mt-2 text-ui-sm leading-5 text-ink-secondary">
            Live answers aren&apos;t switched on yet, so this is a sample answer drawn from the filings. You asked:
            “{question}”
          </p>
        )}
      </div>
      <AnswerView answer={sampleAnswer} />
    </div>
  );
}
