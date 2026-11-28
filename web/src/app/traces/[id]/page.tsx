import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { TraceWaterfall, type Step } from "@/components/trace-waterfall";
import { api } from "@/lib/api";

export const metadata: Metadata = { title: "How it was answered" };

export default function TracePage({ params }: PageProps<"/traces/[id]">) {
  return (
    <main className="min-h-[70dvh] bg-dusk text-on-dark">
      <div className="wrap flex flex-col gap-8 py-10">
        <Suspense fallback={<p className="text-body text-fog">Loading the steps…</p>}>
          <Trace params={params} />
        </Suspense>
      </div>
    </main>
  );
}

async function Trace({ params }: { params: PageProps<"/traces/[id]">["params"] }) {
  const { id } = await params;
  // The id is the link's secret: 32 hex digits from an answer's footer. The API answers 404 to anything else.
  if (!/^[0-9a-f]{32}$/.test(id)) notFound();
  const r = await api(`/traces/${id}`);
  if (r.status === 404) notFound();
  if (!r.ok) throw new Error(`trace ${id}: ${r.status}`);
  const steps: Step[] = await r.json();

  const ask = steps.find((s) => s.name === "ask");
  const calls = steps.filter((s) => s.name.startsWith("generate_content"));
  const tokens = calls.reduce(
    (n, s) =>
      n +
      Number(s.attributes["gen_ai.usage.input_tokens"] ?? 0) +
      Number(s.attributes["gen_ai.usage.output_tokens"] ?? 0),
    0,
  );
  const cost = ask?.attributes["parakh.cost_usd"];
  const stats = [
    { label: "Time", value: ask ? `${(ask.ms / 1000).toFixed(1)} s` : "—" },
    { label: "Model calls", value: String(calls.length) },
    { label: "Tokens", value: tokens.toLocaleString("en-IN") },
    { label: "List-price cost", value: typeof cost === "number" ? `$${cost.toFixed(4)}` : "—" },
  ];

  return (
    <>
      <header className="flex max-w-3xl flex-col gap-3">
        <p className="text-eyebrow font-medium uppercase text-fog">
          How this was answered · {String(ask?.attributes["parakh.engine"] ?? "")}
        </p>
        <h1 className="text-h2 font-display">{String(ask?.attributes["parakh.question"] ?? "An answer")}</h1>
      </header>
      <dl className="grid grid-cols-2 gap-6 sm:grid-cols-4">
        {stats.map((s) => (
          <div key={s.label} className="flex flex-col gap-1">
            <dt className="text-ui-sm text-fog">{s.label}</dt>
            <dd className="text-h2 font-display tabular-nums">{s.value}</dd>
          </div>
        ))}
      </dl>
      <TraceWaterfall steps={steps} />
    </>
  );
}
