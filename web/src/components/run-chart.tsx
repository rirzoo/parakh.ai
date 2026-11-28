"use client";

import { useState } from "react";
import { engineColors, engineNames, num, type Run } from "@/lib/evals";

const W = 360, H = 170, L = 36, R = 12, T = 12, B = 26; // prettier-ignore

/** One measure over the eval runs, a line per engine (named by the legend above the charts, and on hover). Runs share one x position each, oldest on the left. */
export function RunChart({
  runs,
  field,
  title,
  unit,
  max,
}: {
  runs: Run[];
  field: string;
  title: string;
  unit: string;
  max?: number;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const points = runs.map((r, i) => ({ i, run: r, value: num(r[field]) }));
  const top = max ?? niceCeil(Math.max(...points.map((p) => p.value ?? 0)));
  const x = (i: number) => L + (runs.length < 2 ? 0 : (i / (runs.length - 1)) * (W - L - R));
  const y = (v: number) => T + (1 - v / top) * (H - T - B);
  const engines = [...new Set(runs.map((r) => r.engine))];
  const shown = hover === null ? null : points[hover];

  return (
    <figure className="flex flex-col gap-2 rounded-md bg-white/[0.04] p-4 ring-1 ring-white/10">
      <figcaption className="flex flex-col gap-0.5">
        <span className="text-ui-sm font-ui text-on-dark">{title}</span>
        <span className="min-h-5 text-legal text-fog" aria-live="polite">
          {shown?.value != null && `${shown.run.commit} · ${engineNames[shown.run.engine]} · ${shown.value}${unit}`}
        </span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${title} over ${runs.length} runs`}>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line x1={L} x2={W - R} y1={y(top * f)} y2={y(top * f)} stroke="rgb(255 255 255 / 0.08)" />
            <text x={L - 6} y={y(top * f)} dy="0.32em" textAnchor="end" className="fill-fog text-[10px]">
              {Math.round(top * f)}
            </text>
          </g>
        ))}
        {runs.map((r, i) => (
          <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="fill-fog text-[9px]">
            {r.date.slice(5)}
          </text>
        ))}
        {engines.map((engine) => {
          const own = points.filter((p) => p.run.engine === engine && p.value !== null);
          return (
            <g key={engine} style={{ color: engineColors[engine] }}>
              <polyline
                points={own.map((p) => `${x(p.i)},${y(p.value!)}`).join(" ")}
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinejoin="round"
              />
              {own.map((p) => (
                <circle
                  key={p.i}
                  cx={x(p.i)}
                  cy={y(p.value!)}
                  r={4}
                  fill="currentColor"
                  stroke="#1b1b28"
                  strokeWidth={2}
                />
              ))}
            </g>
          );
        })}
        {shown && <line x1={x(shown.i)} x2={x(shown.i)} y1={T} y2={H - B} stroke="rgb(255 255 255 / 0.25)" />}
        {/* Hit areas wider than the dots: one column per run. */}
        {runs.map((_, i) => (
          <rect
            key={i}
            x={x(i) - 14}
            y={T}
            width={28}
            height={H - T - B}
            fill="transparent"
            onPointerEnter={() => setHover(i)}
            onPointerLeave={() => setHover(null)}
          />
        ))}
      </svg>
    </figure>
  );
}

/** 9,775 → 10,000; 266 → 300: an axis top a reader can take in at a glance. */
function niceCeil(v: number): number {
  if (v <= 0) return 1;
  const step = 10 ** Math.floor(Math.log10(v));
  return Math.ceil(v / step) * step;
}
