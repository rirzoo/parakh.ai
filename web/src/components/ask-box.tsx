import Form from "next/form";
import { ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";

// Mercury's email-capture capsule, used as the question box. A GET form to /ask, so it works without JS too.
export function AskBox({
  defaultValue,
  tone = "light",
  className,
}: {
  defaultValue?: string;
  tone?: "light" | "dark";
  className?: string;
}) {
  const dark = tone === "dark";
  return (
    <Form
      action="/ask"
      role="search"
      className={cn(
        "flex w-full items-center gap-1 rounded-full p-1 pl-5 transition-shadow focus-within:ring-2 focus-within:ring-primary/60",
        dark ? "bg-white/10 ring-1 ring-white/15 backdrop-blur-md" : "bg-surface ring-1 ring-input",
        className,
      )}
    >
      <label htmlFor={`q-${tone}`} className="sr-only">
        Ask a question about a company&apos;s filings
      </label>
      <input
        id={`q-${tone}`}
        name="q"
        required
        defaultValue={defaultValue}
        placeholder="Ask about TCS, Infosys, Maruti Suzuki…"
        autoComplete="off"
        className={cn(
          "h-11 min-w-0 flex-1 bg-transparent text-ui font-ui outline-none",
          dark ? "text-on-dark placeholder:text-fog/70" : "text-ink placeholder:text-ink-secondary/60",
        )}
      />
      <button
        type="submit"
        className="flex h-10 shrink-0 items-center gap-2 rounded-xl bg-primary px-5 text-ui font-ui text-on-primary transition-colors hover:bg-[#4458e0]"
      >
        Ask
        <ArrowRight className="size-4" aria-hidden="true" />
      </button>
    </Form>
  );
}
