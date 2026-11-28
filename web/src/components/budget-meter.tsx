import { connection } from "next/server";
import { api, apiConfigured } from "@/lib/api";

/** How much of today's shared demo budget is left (GET /me as the guest). Nothing if the API can't say. */
export async function BudgetMeter() {
  // Request time first: built without API settings, an early return would be prerendered as the page's answer.
  await connection();
  if (!apiConfigured) return null;
  const me = await api("/me")
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null); // the API being down shouldn't break every page's nav
  if (!me) return null;
  const left = Math.max(0, Math.round(100 * (1 - me.tokensToday / me.dailyTokens)));
  // ponytail: read once per page load; it doesn't tick down while answers stream (the layout isn't re-rendered).
  return (
    <div
      className="hidden items-center gap-2.5 text-ui-sm text-fog lg:flex"
      title={`${me.tokensToday.toLocaleString("en-IN")} of ${me.dailyTokens.toLocaleString("en-IN")} tokens used today. Resets 05:30 IST.`}
    >
      <span>Demo budget</span>
      <meter min={0} max={100} low={20} optimum={100} value={left} className="sr-only">
        {left}%
      </meter>
      <span aria-hidden="true" className="h-1.5 w-16 overflow-hidden rounded-full bg-white/10">
        <span className="block h-full rounded-full bg-periwinkle" style={{ width: `${left}%` }} />
      </span>
      <span className="tabular-nums text-on-dark">{left}% left</span>
    </div>
  );
}
