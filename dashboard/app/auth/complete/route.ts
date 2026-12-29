// Last step of sign-in. The API sends the browser here with a one-time code; this server swaps
// it for a session token and keeps that token in an httpOnly cookie. The token itself never
// appears in a URL or in page scripts.

import { cookies } from "next/headers";
import type { NextRequest } from "next/server";

import { API_INTERNAL, SESSION_COOKIE } from "@/lib/api";

const FOURTEEN_DAYS = 14 * 24 * 3600;

function go(path: string): Response {
  // A relative address keeps the visitor on whatever host they used to reach this site.
  return new Response(null, { status: 303, headers: { Location: path } });
}

export async function GET(request: NextRequest): Promise<Response> {
  const code = request.nextUrl.searchParams.get("code") ?? "";
  if (code.length < 20 || code.length > 200) return go("/login?failed=1");

  const response = await fetch(`${API_INTERNAL}/v1/auth/web/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
    cache: "no-store",
  });
  if (!response.ok) return go("/login?failed=1");
  const { token } = (await response.json()) as { token: string };

  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: FOURTEEN_DAYS,
  });
  return go("/dashboard");
}
