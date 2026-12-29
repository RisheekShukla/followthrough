// Browser-side calls for the few actions that change something. They go to this site's own
// /api/v1/... address, which passes them to the API with the session cookie.

type Method = "PATCH" | "PUT" | "POST" | "DELETE";

/** An error whose message is safe and useful to show to the user as it is. */
export class Rejected extends Error {}

export async function change(method: Method, path: string, body?: unknown): Promise<void> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 401) {
    window.location.assign("/login?expired=1");
    throw new Error("Signed out");
  }
  if (response.status === 409 || response.status === 422) {
    const data = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    if (typeof data?.detail === "string") throw new Rejected(data.detail);
  }
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
}
