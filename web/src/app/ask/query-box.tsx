"use client";

import { useSearchParams } from "next/navigation";
import { ViewTransition } from "react";
import { AskBox } from "@/components/ask-box";

// Reads the question on the client, so the box is already filled in the first frame after navigating from the
// landing. That is what lets the landing's box glide here instead of disappearing and reappearing.
export function QueryBox() {
  const q = useSearchParams().get("q") ?? "";
  return (
    <ViewTransition name="ask-box" share="glide" default="none">
      {/* key: a new question replaces the uncontrolled input, so its text updates. */}
      <AskBox key={q} defaultValue={q} />
    </ViewTransition>
  );
}
