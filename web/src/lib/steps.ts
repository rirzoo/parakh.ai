// Plain names for the steps /ask streams (OpenTelemetry span names from the engines). null: not worth showing.
const labels: Record<string, string | null> = {
  retrieve: "Searched the filings",
  "invoke_node retrieve": "Searched the filings",
  "invoke_agent planner": "Planned what to look up",
  "invoke_node split": "Split it into searches",
  "invoke_node gather": "Gathered the sources",
  "invoke_agent answerer": "Drafted the answer",
  "invoke_node critic": "Checked every number and quote",
  "invoke_node refuse": "Found nothing to cite",
  "invoke_agent parakh": "Agent finished",
  "execute_tool set_model_response": null, // how ADK returns the agent's structured answer
  ask: null, // the whole answer; it arrives right after
};

export function stepLabel(name: string): string | null {
  if (name in labels) return labels[name];
  if (name.startsWith("generate_content")) return "Asked Gemini";
  if (name.startsWith("invoke_workflow")) return null;
  if (name.startsWith("execute_tool ")) return `Used ${name.slice("execute_tool ".length)}`;
  return name;
}

export type Engine = "rag" | "agent" | "multi";

export const engines: { value: Engine; label: string; about: string }[] = [
  { value: "rag", label: "Quick", about: "Search once, answer in one model call" },
  { value: "agent", label: "Agent", about: "An agent picks its own lookups and searches" },
  { value: "multi", label: "Agent + critic", about: "Plan, search in parallel, then check every number" },
];

export function toEngine(value: unknown): Engine {
  return engines.some((e) => e.value === value) ? (value as Engine) : "rag";
}
