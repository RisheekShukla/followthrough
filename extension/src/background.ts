/**
 * Background service worker: the only part of the extension that talks to the backend.
 * It holds the session token, so the token never enters Gmail's page.
 */
import { API_BASE, REGISTER_TIMEOUT_MS } from "./config";
import type { LatestMessage, Ratio, Summary } from "./summary";
import { refusalError, type RegisterResult, type Reply, type Request, type SessionState } from "./messages";

interface Stored {
  token?: string;
  email?: string;
  trackByDefault?: boolean;
}

const load = () => chrome.storage.local.get(["token", "email", "trackByDefault"]) as Promise<Stored>;

async function api<T>(path: string, init: RequestInit, timeoutMs: number): Promise<T> {
  const { token } = await load();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
    if (response.status === 401) await chrome.storage.local.remove(["token", "email"]);
    if (response.status === 403) {
      // A deliberate "do not track this one", with the reason for the sender.
      const body = (await response.json().catch(() => null)) as { detail?: { code?: string } } | null;
      if (body?.detail?.code) throw refusalError(body.detail.code);
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return (await response.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

async function getState(): Promise<SessionState> {
  const stored = await load();
  const state: SessionState = {
    signedIn: Boolean(stored.token),
    email: stored.email ?? null,
    gmailConnected: false,
    trackByDefault: stored.trackByDefault ?? true,
  };
  if (!state.signedIn) return state;
  try {
    const me = await api<{ gmail_connected: boolean }>("/v1/me", { method: "GET" }, 4000);
    state.gmailConnected = me.gmail_connected;
    state.signedIn = Boolean((await load()).token);
  } catch {
    // Offline or server down: report what we know. Sending stays unaffected either way.
  }
  return state;
}

const SUMMARY_DAYS = 7;

/** Recent numbers for the popup, read from the same endpoints the dashboard uses. */
async function getSummary(): Promise<Summary> {
  const [overview, latest] = await Promise.all([
    api<{ sent: number; opened: Ratio; clicked: Ratio; replied: Ratio; follow_ups_due: number }>(
      `/v1/analytics/overview?days=${SUMMARY_DAYS}`,
      { method: "GET" },
      6000,
    ),
    api<{ items: LatestMessage[] }>("/v1/messages?limit=3", { method: "GET" }, 6000),
  ]);
  return {
    days: SUMMARY_DAYS,
    sent: overview.sent,
    opened: overview.opened,
    clicked: overview.clicked,
    replied: overview.replied,
    followUpsDue: overview.follow_ups_due,
    latest: latest.items.map(({ id, subject, recipient, sent_at, state }) => ({ id, subject, recipient, sent_at, state })),
  };
}

async function signIn(): Promise<SessionState> {
  const redirect = chrome.identity.getRedirectURL();
  const url = `${API_BASE}/v1/auth/extension/start?redirect_uri=${encodeURIComponent(redirect)}`;
  const finalUrl = await chrome.identity.launchWebAuthFlow({ url, interactive: true });
  const code = finalUrl ? new URL(finalUrl).searchParams.get("code") : null;
  if (!code) throw new Error("Sign-in was cancelled");
  const result = await api<{ token: string; email: string }>(
    "/v1/auth/extension/token",
    { method: "POST", body: JSON.stringify({ code }) },
    8000,
  );
  await chrome.storage.local.set({ token: result.token, email: result.email });
  return getState();
}

async function handle(request: Request): Promise<unknown> {
  switch (request.type) {
    case "getState":
      return getState();
    case "getSummary":
      return getSummary();
    case "signIn":
      return signIn();
    case "signOut":
      await api("/v1/auth/logout", { method: "POST" }, 4000).catch(() => undefined);
      await chrome.storage.local.remove(["token", "email"]);
      return getState();
    case "setTrackByDefault":
      await chrome.storage.local.set({ trackByDefault: request.value });
      return getState();
    case "register":
      return api<RegisterResult>(
        "/v1/tracked-messages",
        { method: "POST", body: JSON.stringify(request.payload) },
        REGISTER_TIMEOUT_MS,
      );
    case "status":
      return api(
        `/v1/tracked-messages/${request.messageId}/status`,
        { method: "PATCH", body: JSON.stringify({ status: request.status }) },
        8000,
      );
    case "senderView":
      return api(
        "/v1/tracked-messages/sender-view",
        { method: "POST", body: JSON.stringify({ tokens: request.tokens }) },
        8000,
      );
  }
}

chrome.runtime.onMessage.addListener((request: Request, _sender, sendResponse) => {
  handle(request)
    .then((value) => sendResponse({ ok: true, value } satisfies Reply<unknown>))
    .catch((error: unknown) => sendResponse({ ok: false, error: String(error) } satisfies Reply<unknown>));
  return true; // keep the channel open for the async reply
});
