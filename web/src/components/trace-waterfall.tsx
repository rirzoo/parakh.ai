"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

/** One span of a trace, as GET /traces/{id} returns it (tree order, with its depth). */
export type Step = {
  depth: number;
  name: string;
  start: string;
  ms: number;
  status: string;
  attributes: Record<string, unknown>;
};

const kinds = [
  { test: (n: string) => n.startsWith("generate_content"), label: "Model call", bar: "bg-primary" },
  { test: (n: string) => n.endsWith("retrieve"), label: "Search", bar: "bg-periwinkle" },
  { test: (n: string) => n.startsWith("execute_tool"), label: "Tool", bar: "bg-[#7fc8b8]" },
  { test: (n: string) => n.startsWith("invoke_"), label: "Agent step", bar: "bg-fog/60" },
  { test: () => true, label: "Request", bar: "bg-slate" },
];
const kindOf = (name: string) => kinds.find((k) => k.test(name))!;

/** A timeline of every step: where each starts and how long it ran, nested by depth. Click one for its details. */
export function TraceWaterfall({ steps }: { steps: Step[] }) {
  const [open, setOpen] = useState<number | null>(null);
  const t0 = Math.min(...steps.map((s) => Date.parse(s.start)));
  const total = Math.max(...steps.map((s) => Date.parse(s.start) - t0 + s.ms), 1);

  return (
    <section aria-labelledby="steps-h" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="steps-h" className="text-eyebrow font-medium uppercase text-fog">
          Steps
        </h2>
        <ul className="flex flex-wrap gap-4 text-ui-sm text-fog" aria-label="Legend">
          {kinds.slice(0, 4).map((k) => (
            <li key={k.label} className="flex items-center gap-1.5">
              <span className={cn("size-2.5 rounded-full", k.bar)} aria-hidden="true" />
              {k.label}
            </li>
          ))}
        </ul>
      </div>
      <ol className="rounded-md bg-white/[0.04] ring-1 ring-white/10">
        {steps.map((s, i) => {
          const left = ((Date.parse(s.start) - t0) / total) * 100;
          const width = Math.max((s.ms / total) * 100, 0.4);
          const failed = s.status === "ERROR";
          return (
            <li key={i} className="border-b border-white/10 last:border-0">
              <button
                type="button"
                aria-expanded={open === i}
                onClick={() => setOpen(open === i ? null : i)}
                className="grid w-full grid-cols-[minmax(0,1fr)] items-center gap-2 px-4 py-2.5 text-left hover:bg-white/[0.04] sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)_4.5rem] sm:gap-4"
              >
                <span className="truncate text-ui-sm text-on-dark" style={{ paddingLeft: `${s.depth * 14}px` }}>
                  {s.name}
                  {failed && <span className="ml-2 text-[#f0a0a0]">failed</span>}
                </span>
                <span className="relative h-2.5 rounded-full bg-white/[0.04]" aria-hidden="true">
                  <span
                    className={cn(
                      "absolute inset-y-0 rounded-full",
                      kindOf(s.name).bar,
                      failed && "ring-2 ring-[#f0a0a0]",
                    )}
                    style={{ left: `${left}%`, width: `${width}%` }}
                  />
                </span>
                <span className="text-right text-ui-sm tabular-nums text-fog">
                  {s.ms >= 1000 ? `${(s.ms / 1000).toFixed(1)} s` : `${s.ms} ms`}
                </span>
              </button>
              {open === i && <Details step={s} />}
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function Details({ step }: { step: Step }) {
  // Short values in a list; long ones (the model's reply, chunk ids) folded, since they can run to pages.
  const entries = Object.entries(step.attributes).map(([k, v]) => [k, typeof v === "string" ? v : JSON.stringify(v)]);
  const short = entries.filter(([, v]) => v.length <= 80);
  const long = entries.filter(([, v]) => v.length > 80);
  return (
    <div className="flex flex-col gap-3 bg-black/20 px-4 py-4">
      <p className="text-ui-sm text-fog">
        {kindOf(step.name).label} · started {new Date(step.start).toLocaleTimeString("en-IN")} · {step.status}
      </p>
      {short.length > 0 && (
        <dl className="grid grid-cols-[minmax(0,auto)_minmax(0,1fr)] gap-x-4 gap-y-1 text-legal">
          {short.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="truncate font-mono text-fog">{k}</dt>
              <dd className="break-all font-mono text-on-dark">{v}</dd>
            </div>
          ))}
        </dl>
      )}
      {long.map(([k, v]) => (
        <details key={k} className="rounded-xs bg-white/[0.04] ring-1 ring-white/10">
          <summary className="cursor-pointer px-3 py-2 font-mono text-legal text-fog">{k}</summary>
          <pre className="max-h-80 overflow-auto px-3 pb-3 font-mono text-legal whitespace-pre-wrap text-on-dark">
            {pretty(v)}
          </pre>
        </details>
      ))}
    </div>
  );
}

function pretty(value: string): string {
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}
