import { cookies } from "next/headers";

import { API_INTERNAL, SESSION_COOKIE } from "@/lib/api";

// POST only, so a link on another site cannot sign the user out.
export async function POST(): Promise<Response> {
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  if (token) {
    // Ends the session on the server too; a failure here must not block signing out locally.
    await fetch(`${API_INTERNAL}/v1/auth/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    }).catch(() => undefined);
  }
  jar.delete(SESSION_COOKIE);
  return new Response(null, { status: 303, headers: { Location: "/login" } });
}
