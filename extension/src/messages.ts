/** Messages between the Gmail content script / popup and the background service worker. */

export interface LinkInput {
  url: string;
  text: string;
}

export interface RegisterPayload {
  idempotency_key: string;
  account_address: string;
  recipient_address: string;
  subject: string | null;
  links: LinkInput[];
}

export interface RegisterResult {
  message_id: string;
  pixel_url: string;
  links: { position: number; url: string; tracked_url: string }[];
}

export interface SessionState {
  signedIn: boolean;
  email: string | null;
  gmailConnected: boolean;
  trackByDefault: boolean;
}

export type Request =
  | { type: "getState" }
  | { type: "getSummary" }
  | { type: "signIn" }
  | { type: "signOut" }
  | { type: "setTrackByDefault"; value: boolean }
  | { type: "register"; payload: RegisterPayload }
  | { type: "status"; messageId: string; status: "sent" | "cancelled" }
  | { type: "senderView"; tokens: string[] };

/**
 * The server may decline to track a message (do-not-track list, plan limit, abuse controls).
 * The email is sent untracked and the sender is told why.
 */
export const REFUSAL_TEXT: Record<string, string> = {
  recipient_not_tracked: "Not tracked: this recipient is on your do-not-track list",
  monthly_limit: "Not tracked: you have used all your tracked emails for this month",
  hourly_limit: "Not tracked: too many tracked emails in the last hour",
  account_disabled: "Not tracked: tracking is switched off for this account",
};
const REFUSED = "refused:";

export function refusalError(code: string): Error {
  return new Error(`${REFUSED}${code}`);
}

/** The refusal code carried by a failed reply, or null if it failed for another reason. */
export function refusalCode(error: string): string | null {
  const at = error.indexOf(REFUSED);
  if (at < 0) return null;
  const code = error.slice(at + REFUSED.length).trim();
  return code in REFUSAL_TEXT ? code : null;
}

export type Reply<T> = { ok: true; value: T } | { ok: false; error: string };

export function ask<T>(request: Request): Promise<Reply<T>> {
  return chrome.runtime
    .sendMessage(request)
    .catch((error: unknown) => ({ ok: false, error: String(error) }) as Reply<T>);
}
