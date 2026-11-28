import { api } from "@/lib/api";

/** Every step of one answer, for the trace explorer. */
export async function GET(_request: Request, ctx: RouteContext<"/api/traces/[id]">) {
  const { id } = await ctx.params;
  if (!/^[0-9a-f]{32}$/.test(id)) return new Response(null, { status: 404 });
  const upstream = await api(`/traces/${id}`);
  return Response.json(await upstream.json(), { status: upstream.status });
}
