import type { NextRequest } from "next/server";
import { api } from "@/lib/api";

/** One annual-report page as a PNG, with the cited quote highlighted when `?highlight=` is given. */
export async function GET(request: NextRequest, ctx: RouteContext<"/api/documents/[id]/page/[n]">) {
  const { id, n } = await ctx.params;
  if (!/^\d+$/.test(id) || !/^\d+$/.test(n)) return new Response(null, { status: 404 });
  const highlight = request.nextUrl.searchParams.get("highlight");
  const query = highlight ? `?${new URLSearchParams({ highlight })}` : "";
  const upstream = await api(`/documents/${id}/page/${n}${query}`);
  if (!upstream.ok) return Response.json(await upstream.json(), { status: upstream.status });
  return new Response(upstream.body, {
    headers: {
      "Content-Type": "image/png",
      "Cache-Control": upstream.headers.get("Cache-Control") ?? "private, max-age=86400",
    },
  });
}
