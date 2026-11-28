import { api } from "@/lib/api";

const engines = ["rag", "agent", "multi"];

/** Streams the API's /ask (Server-Sent Events) through unchanged, asked as the guest. */
export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  const question = typeof body?.question === "string" ? body.question.trim() : "";
  const engine = body?.engine ?? "rag";
  if (!question || question.length > 500 || !engines.includes(engine)) {
    return Response.json({ detail: "ask a question of 1 to 500 characters" }, { status: 422 });
  }
  // request.signal: when the visitor leaves or cancels, the API's stream is closed too, which frees the
  // guest's one-answer-at-a-time slot.
  const upstream = await api("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, engine }),
    signal: request.signal,
  });
  if (!upstream.ok) return Response.json(await upstream.json(), { status: upstream.status });
  return new Response(upstream.body, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", "X-Accel-Buffering": "no" },
  });
}
