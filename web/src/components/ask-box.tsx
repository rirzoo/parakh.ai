import Form from "next/form";
import { ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";

// Mercury's email-capture capsule, used as the question box. A GET form to /ask, so it works without JS too.
// It is 36rem wide on both the landing and the Ask page, so the move between them is a glide with no stretching.
export function AskBox({ defaultValue, className }: { defaultValue?: string; className?: string }) {
  return (
    <Form
      action="/ask"
      id="ask-form" // the engine picker on /ask joins this form through its inputs' form="ask-form"
      role="search"
      className={cn(
        "flex w-full items-center gap-1 rounded-full bg-white/10 p-1 pl-5 ring-1 ring-white/15 backdrop-blur-md transition-shadow focus-within:ring-2 focus-within:ring-primary/60 sm:w-[36rem]",
        className,
      )}
    >
      <label htmlFor="q" className="sr-only">
        Ask a question about a company&apos;s filings
      </label>
      <input
        id="q"
        name="q"
        required
        defaultValue={defaultValue}
        placeholder="Ask about TCS, Infosys, Maruti Suzuki…"
        autoComplete="off"
        className="h-11 min-w-0 flex-1 bg-transparent text-ui font-ui text-on-dark outline-none placeholder:text-fog/70"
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
