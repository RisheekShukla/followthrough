// Browser-side calls for the few actions that change something. They go to this site's own
// /api/v1/... address, which passes them to the API with the session cookie.

export async function change(method: "PATCH" | "PUT" | "POST", path: string, body?: unknown) {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 401) {
    window.location.assign("/login?expired=1");
    throw new Error("Signed out");
  }
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
}
