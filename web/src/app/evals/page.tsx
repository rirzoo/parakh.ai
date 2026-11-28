import type { Metadata } from "next";
import { Suspense } from "react";
import { connection } from "next/server";
import { RunChart } from "@/components/run-chart";
import { api, apiConfigured } from "@/lib/api";
import { engineColors, engineNames, smokeRuns, type Run } from "@/lib/evals";

export const metadata: Metadata = { title: "Evals" };

export default function EvalsPage() {
  return (
    <main className="min-h-[70dvh] bg-dusk text-on-dark">
      <div className="wrap flex flex-col gap-10 py-10">
        <header className="flex max-w-3xl flex-col gap-3">
          <h1 className="text-h1 font-display">How well it answers</h1>
          <p className="text-body-lg text-fog">
            Every change to retrieval, the agents or the prompts is scored on a fixed set of questions with known
            answers from the filings: are the numbers right, are the quotes real, does it refuse what the filings
            don&apos;t say. These are the recorded runs.
          </p>
        </header>
        <Suspense fallback={<p className="text-body text-fog">Loading the runs…</p>}>
          <Runs />
        </Suspense>
      </div>
    </main>
  );
}

const scores = [
  { field: "numeric", label: "Numbers right" },
  { field: "passage", label: "Passage answers right" },
  { field: "citation support", label: "Citations that hold up" },
  { field: "refusal", label: "Correct refusals" },
];

async function Runs() {
  await connection(); // before the check: an image is built without API settings, so it must not be prerendered
  if (!apiConfigured)
    return <p className="text-body text-fog">The eval runs come from the API, which isn&apos;t configured.</p>;
  const r = await api("/evals");
  if (!r.ok) throw new Error(`/evals: ${r.status}`);
  const runs: Run[] = await r.json();
  const smoke = smokeRuns(runs);
  const latest = smoke.at(-1);

  return (
    <>
      {latest && (
        <section aria-labelledby="latest-h" className="flex flex-col gap-4">
          <h2 id="latest-h" className="text-eyebrow font-medium uppercase text-fog">
            Latest run · {latest.date} · {engineNames[latest.engine] ?? latest.engine} · {latest.n} questions
          </h2>
          <dl className="grid grid-cols-2 gap-6 sm:grid-cols-4">
            {scores.map((s) => (
              <div key={s.field} className="flex flex-col gap-1">
                <dt className="text-ui-sm text-fog">{s.label}</dt>
                <dd className="text-h1 font-display tabular-nums">{latest[s.field].split(" ")[0]}</dd>
                <dd className="text-legal text-fog">{latest[s.field].split(" ")[1]}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <section aria-labelledby="trend-h" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 id="trend-h" className="text-eyebrow font-medium uppercase text-fog">
            Over time · smoke set
          </h2>
          <ul className="flex gap-4 text-ui-sm text-fog" aria-label="Engines">
            {Object.entries(engineNames).map(([engine, name]) => (
              <li key={engine} className="flex items-center gap-1.5">
                <span
                  className="size-2.5 rounded-full"
                  style={{ background: engineColors[engine] }}
                  aria-hidden="true"
                />
                {name}
              </li>
            ))}
          </ul>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          <RunChart runs={smoke} field="passage" title="Passage answers right" unit="%" max={100} />
          <RunChart runs={smoke} field="p95 s" title="Slowest answers (p95, seconds)" unit=" s" />
          <RunChart runs={smoke} field="tokens/q" title="Tokens per question (cost)" unit="" />
        </div>
        <p className="text-legal text-fog">
          Cost follows tokens: at the model&apos;s list price ($0.30 per million in, $2.50 per million out), 9,000
          tokens cost about a third of a cent. Hover a run to see its commit.
        </p>
      </section>

      <section aria-labelledby="table-h" className="flex flex-col gap-4">
        <h2 id="table-h" className="text-eyebrow font-medium uppercase text-fog">
          Every run
        </h2>
        <div className="overflow-x-auto rounded-md bg-white/[0.04] ring-1 ring-white/10">
          <table className="w-full text-ui-sm">
            <thead>
              <tr className="border-b border-white/10">
                {Object.keys(runs[0] ?? {}).map((h) => (
                  <th
                    key={h}
                    scope="col"
                    className="px-3 py-3 text-left text-eyebrow font-medium whitespace-nowrap uppercase text-fog"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {runs.toReversed().map((run, i) => (
                <tr key={i} className="border-b border-white/10 last:border-0">
                  {Object.values(run).map((v, j) => (
                    <td key={j} className="px-3 py-2.5 whitespace-nowrap tabular-nums text-on-dark">
                      {v}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
