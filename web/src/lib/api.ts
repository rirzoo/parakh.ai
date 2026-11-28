import "server-only";
import { connection } from "next/server";

// The web server calls the parakh API (backend/src/parakh/api.py) as one guest user, so visitors never sign in.
// The browser only sees this app's own /api/* routes; the token and the API's address stay on the server.

const { API_URL, GUEST_EMAIL, GUEST_PASSWORD } = process.env;

/** False when the server has no API settings (e.g. a build or a dev run without web/.env.local). */
export const apiConfigured = Boolean(API_URL && GUEST_EMAIL && GUEST_PASSWORD);

let token: { value: string; expires: number } | null = null;

async function login(): Promise<string> {
  const r = await fetch(new URL("/auth/token", API_URL), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: GUEST_EMAIL, password: GUEST_PASSWORD }),
    cache: "no-store",
  });
  if (!r.ok) throw new Error(`guest login failed: ${r.status}`);
  // Tokens last 12 h (auth.TOKEN_HOURS); log in again an hour early.
  token = { value: (await r.json()).access_token, expires: Date.now() + 11 * 3600_000 };
  return token.value;
}

/** `fetch` against the API as the guest. Logs in when needed, and once more if the token is refused. */
export async function api(path: string, init: RequestInit = {}): Promise<Response> {
  await connection(); // live data: never part of a prerendered page (and the token clock reads Date.now())
  if (!apiConfigured) throw new Error("set API_URL, GUEST_EMAIL and GUEST_PASSWORD");
  const call = async (bearer: string) =>
    fetch(new URL(path, API_URL), {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${bearer}` },
      cache: "no-store",
    });
  const current = token && token.expires > Date.now() ? token.value : await login();
  const r = await call(current);
  return r.status === 401 ? call(await login()) : r; // e.g. the API's JWT_SECRET was rotated
}
