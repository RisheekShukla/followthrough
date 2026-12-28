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
  | { type: "signIn" }
  | { type: "signOut" }
  | { type: "setTrackByDefault"; value: boolean }
  | { type: "register"; payload: RegisterPayload }
  | { type: "status"; messageId: string; status: "sent" | "cancelled" }
  | { type: "senderView"; tokens: string[] };

export type Reply<T> = { ok: true; value: T } | { ok: false; error: string };

export function ask<T>(request: Request): Promise<Reply<T>> {
  return chrome.runtime
    .sendMessage(request)
    .catch((error: unknown) => ({ ok: false, error: String(error) }) as Reply<T>);
}
