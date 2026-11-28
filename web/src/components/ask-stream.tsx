"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, LoaderCircle, RotateCw } from "lucide-react";
import { AnswerView } from "@/components/answer-view";
import { sampleAnswer } from "@/fixtures/answer";
import { readEvents } from "@/lib/sse";
import { stepLabel, type Engine } from "@/lib/steps";
import type { Answer } from "@/lib/types";

type Step = { name: string; ms: number };
type Problem = { kind: "budget" | "busy" | "failed" | "offline" | "invalid"; detail?: string };
type State =
  | { phase: "asking"; steps: Step[] }
  | { phase: "answered"; answer: Answer }
  | { phase: "cancelled" | "problem"; steps: Step[]; problem?: Problem };

const pill =
  "inline-flex h-9 items-center gap-2 rounded-pill bg-white/10 px-4 text-ui-sm font-ui text-on-dark ring-1 ring-white/10 hover:bg-white/15";

/** Asks /api/ask and shows each step as it finishes, then the answer. One instance per question and engine. */
export function AskStream({ question, engine }: { question: string; engine: Engine }) {
  const key = `parakh:answer:${engine}:${question}`;
  const [state, setState] = useState<State>({ phase: "asking", steps: [] });
  const [started, setStarted] = useState(() => Date.now());
  const [attempt, setAttempt] = useState(0);
  const run = useRef<{ attempt: number; controller: AbortController; timer?: number } | null>(null);
  const answerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // React's dev mode mounts, unmounts and remounts once. Aborting on that first unmount would send a second
    // question while the API still holds the first one's slot, so the abort waits a tick and a remount cancels it.
    if (run.current?.attempt === attempt) {
      clearTimeout(run.current.timer);
    } else {
      const controller = new AbortController();
      run.current = { attempt, controller };
      ask(controller.signal);
    }
    const current = run.current;
    return () => {
      current.timer = window.setTimeout(() => current.controller.abort(), 0);
    };

    async function ask(signal: AbortSignal) {
      const cached = readCache(key);
      if (cached) return setState({ phase: "answered", answer: cached });
      const steps: Step[] = [];
      const fail = (problem: Problem) => setState({ phase: "problem", steps: [...steps], problem });
      try {
        const r = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, engine }),
          signal,
        });
        if (!r.ok || !r.body) {
          const detail = (await r.json().catch(() => null))?.detail;
          // Before the stream starts, a 429 is the daily budget; one mid-stream is the one-at-a-time slot.
          if (r.status === 429) return fail({ kind: "budget", detail });
          if (r.status === 422 || r.status === 403) return fail({ kind: "invalid", detail });
          return fail({ kind: "offline" });
        }
        for await (const { event, data } of readEvents(r.body)) {
          if (event === "step") {
            steps.push(data as Step);
            setState({ phase: "asking", steps: [...steps] });
          } else if (event === "answer") {
            writeCache(key, data as Answer);
            setState({ phase: "answered", answer: data as Answer });
            // The answer takes the progress list's place, so it's already in view: don't scroll.
            requestAnimationFrame(() => answerRef.current?.focus({ preventScroll: true }));
            return;
          } else if (event === "error") {
            const { status, detail } = data as { status: number; detail: string };
            return fail({ kind: status === 429 ? "busy" : "failed", detail });
          }
        }
        fail({ kind: "failed" }); // the stream ended without an answer
      } catch {
        if (!signal.aborted) fail({ kind: "offline" });
      }
    }
  }, [key, question, engine, attempt]);

  function cancel() {
    run.current?.controller.abort();
    setState((s) => ({ phase: "cancelled", steps: s.phase === "asking" ? s.steps : [] }));
  }

  function retry() {
    setStarted(Date.now());
    setState({ phase: "asking", steps: [] });
    setAttempt((n) => n + 1);
  }

  const heading = <h1 className="text-h2 font-display">{question}</h1>;

  if (state.phase === "answered") {
    const a = state.answer;
    return (
      <div ref={answerRef} tabIndex={-1} className="outline-none">
        <AnswerView answer={a}>{heading}</AnswerView>
        <p className="mt-10 flex flex-wrap items-center gap-x-2 gap-y-1 text-ui-sm text-fog">
          <span>{a.model}</span>·<span>{a.tokens.toLocaleString("en-IN")} tokens</span>·<span>{a.seconds} s</span>
          {a.traceId && (
            <>
              ·
              <Link
                href={`/traces/${a.traceId}`}
                className="inline-flex items-center gap-1 text-periwinkle hover:underline"
              >
                How this was answered <ArrowRight className="size-3.5" aria-hidden="true" />
              </Link>
            </>
          )}
        </p>
      </div>
    );
  }

  const problem = state.phase === "problem" ? state.problem : undefined;
  const withSample = problem?.kind === "budget" || problem?.kind === "offline";
  return (
    <>
      <div className="flex max-w-3xl flex-col gap-6 pt-2">
        {heading}
        <Progress steps={state.steps} started={started} working={state.phase === "asking"} />
        {state.phase === "asking" && (
          <>
            <button type="button" onClick={cancel} className={`${pill} w-fit`}>
              Cancel
            </button>
            <Skeleton />
          </>
        )}
        {state.phase === "cancelled" && (
          <p className="flex flex-wrap items-center gap-3 text-body text-fog">
            Cancelled.
            <button type="button" onClick={retry} className={pill}>
              <RotateCw className="size-4" aria-hidden="true" /> Ask again
            </button>
          </p>
        )}
        {problem && <ProblemNote problem={problem} onRetry={retry} />}
      </div>
      {withSample && (
        <div className="pt-12">
          <AnswerView answer={sampleAnswer}>
            <p className="text-eyebrow font-medium uppercase text-fog">Sample answer</p>
            <h2 className="text-h2 font-display">{sampleAnswer.question}</h2>
          </AnswerView>
        </div>
      )}
    </>
  );
}

function Progress({ steps, started, working }: { steps: Step[]; started: number; working: boolean }) {
  const [now, setNow] = useState(started);
  useEffect(() => {
    if (!working) return;
    const id = setInterval(() => setNow(Date.now()), 100);
    return () => clearInterval(id);
  }, [working]);

  const shown = steps.map((s) => ({ ...s, label: stepLabel(s.name) })).filter((s) => s.label);
  return (
    <ol aria-live="polite" aria-label="Progress" className="flex flex-col gap-2.5">
      {shown.map((s, i) => (
        <li key={i} className="flex items-center gap-3 text-body text-on-dark">
          <Check className="size-4 shrink-0 text-periwinkle" aria-hidden="true" />
          {s.label}
          <span className="text-ui-sm tabular-nums text-fog">{(s.ms / 1000).toFixed(1)} s</span>
        </li>
      ))}
      {working && (
        <li className="flex items-center gap-3 text-body text-fog">
          <LoaderCircle className="size-4 shrink-0 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          Working…
          <span className="text-ui-sm tabular-nums" aria-hidden="true">
            {((now - started) / 1000).toFixed(1)} s
          </span>
        </li>
      )}
    </ol>
  );
}

function Skeleton() {
  return (
    <div aria-hidden="true" className="flex flex-col gap-3 pt-2">
      {["w-full", "w-11/12", "w-4/5", "w-2/3"].map((w) => (
        <div key={w} className={`h-4 ${w} animate-pulse rounded-xs bg-white/[0.07] motion-reduce:animate-none`} />
      ))}
    </div>
  );
}

const messages: Record<Problem["kind"], string> = {
  budget: "Today's demo budget is used up. It resets at 05:30 IST. Here is a sample answer in the meantime.",
  busy: "Someone else's question is being answered right now. Try again in a few seconds.",
  failed: "Couldn't answer this one. The model or a search step failed.",
  offline: "Live answers aren't reachable right now. Here is a sample answer in the meantime.",
  invalid: "That question can't be asked.",
};

function ProblemNote({ problem, onRetry }: { problem: Problem; onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-col gap-3 rounded-md bg-white/[0.05] p-4 ring-1 ring-white/10">
      <p className="text-body text-on-dark">{messages[problem.kind]}</p>
      {problem.kind === "invalid" && problem.detail && <p className="text-ui-sm text-fog">{problem.detail}</p>}
      {(problem.kind === "busy" || problem.kind === "failed") && (
        <button type="button" onClick={onRetry} className={`${pill} w-fit`}>
          <RotateCw className="size-4" aria-hidden="true" /> Try again
        </button>
      )}
    </div>
  );
}

// Finished answers are kept for this tab, so going back or reloading doesn't ask (and spend tokens) again.
function readCache(key: string): Answer | null {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as Answer) : null;
  } catch {
    return null; // storage blocked: just ask
  }
}

function writeCache(key: string, answer: Answer) {
  try {
    sessionStorage.setItem(key, JSON.stringify(answer));
  } catch {
    // full or blocked: the answer still shows
  }
}
