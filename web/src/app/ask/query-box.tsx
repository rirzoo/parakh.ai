"use client";

import { useSearchParams } from "next/navigation";
import { ViewTransition } from "react";
import { AskBox } from "@/components/ask-box";
import { engines, toEngine } from "@/lib/steps";

// Reads the question on the client, so the box is already filled in the first frame after navigating from the
// landing. That is what lets the landing's box glide here instead of disappearing and reappearing.
export function QueryBox() {
  const params = useSearchParams();
  const q = params.get("q") ?? "";
  const engine = toEngine(params.get("engine"));
  return (
    <>
      <ViewTransition name="ask-box" share="glide" default="none">
        {/* key: a new question replaces the uncontrolled input, so its text updates. */}
        <AskBox key={q} defaultValue={q} />
      </ViewTransition>
      {/* Outside the box, so the box keeps its size for the glide. form="ask-form" still sends the choice with it.
          Picking one doesn't re-ask: that would spend tokens on a click. It applies to the next Ask. */}
      <fieldset key={engine} className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
        <legend className="sr-only">Answer with</legend>
        <span aria-hidden="true" className="text-ui-sm text-fog">
          Answer with
        </span>
        <div className="flex rounded-pill bg-white/[0.06] p-0.5 ring-1 ring-white/10">
          {engines.map((e) => (
            <label
              key={e.value}
              title={e.about}
              className="flex h-8 cursor-pointer items-center rounded-pill px-3.5 text-ui-sm font-ui text-fog transition-colors hover:text-on-dark has-[:checked]:bg-white/15 has-[:checked]:text-on-dark has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary/60"
            >
              <input
                type="radio"
                name="engine"
                value={e.value}
                form="ask-form"
                defaultChecked={e.value === engine}
                className="sr-only"
                aria-describedby={`engine-${e.value}`}
              />
              {e.label}
              <span id={`engine-${e.value}`} className="sr-only">
                {e.about}
              </span>
            </label>
          ))}
        </div>
      </fieldset>
    </>
  );
}
