/** Pure DOM logic for adding tracking to a draft and recognising our own pixels. */
import { API_BASE } from "../config";
import type { LinkInput, RegisterResult } from "../messages";

const PIXEL_PREFIX = `${API_BASE}/p/`;
const LINK_PREFIX = `${API_BASE}/r/`;
const PIXEL_TOKEN = /\/p\/([A-Za-z0-9_-]{16,128})\.png/;
const QUOTED = ".gmail_quote, blockquote";

export type Ineligible = "no_recipient" | "multiple_recipients" | "no_account";

/** P0 tracks one-to-one emails only (PRD section 3). */
export function eligibility(recipients: string[], account: string | null): Ineligible | null {
  if (!account) return "no_account";
  if (recipients.length === 0) return "no_recipient";
  if (recipients.length > 1) return "multiple_recipients";
  return null;
}

export const INELIGIBLE_REASON: Record<Ineligible, string> = {
  no_recipient: "Add a recipient to track this email",
  multiple_recipients: "Tracking works for emails to one recipient",
  no_account: "Could not tell which Gmail account is sending",
};

/** Links the sender wrote, in document order. Links inside quoted replies are left alone. */
export function collectLinks(body: HTMLElement): HTMLAnchorElement[] {
  return [...body.querySelectorAll<HTMLAnchorElement>("a[href]")].filter(
    (anchor) => anchor.closest(QUOTED) === null,
  );
}

export function describeLinks(anchors: HTMLAnchorElement[]): LinkInput[] {
  return anchors.map((anchor) => ({
    url: anchor.getAttribute("href") ?? "",
    text: (anchor.textContent ?? "").trim().slice(0, 2000),
  }));
}

/**
 * Rewrite the links the server agreed to track and add the open pixel.
 * Returns a map from tracked URL back to the original, so the change can be undone.
 */
export function applyTracking(
  body: HTMLElement,
  anchors: HTMLAnchorElement[],
  result: RegisterResult,
): Record<string, string> {
  const originals: Record<string, string> = {};
  for (const link of result.links) {
    const anchor = anchors[link.position];
    if (!anchor || !link.tracked_url.startsWith(LINK_PREFIX)) continue;
    originals[link.tracked_url] = anchor.getAttribute("href") ?? link.url;
    anchor.setAttribute("href", link.tracked_url);
  }
  if (result.pixel_url.startsWith(PIXEL_PREFIX)) {
    const pixel = body.ownerDocument.createElement("img");
    pixel.src = result.pixel_url;
    pixel.width = 1;
    pixel.height = 1;
    pixel.alt = "";
    pixel.setAttribute("style", "border:0;width:1px;height:1px");
    // Keep the pixel with the sender's own text, above any quoted conversation.
    const quote = [...body.children].find((child) => child.matches(QUOTED));
    body.insertBefore(pixel, quote ?? null);
  }
  return originals;
}

/** Undo applyTracking: used when a send is retried, so tracking is never added twice. */
export function stripTracking(body: HTMLElement, originals: Record<string, string> = {}): void {
  for (const image of body.querySelectorAll<HTMLImageElement>("img")) {
    if ((image.getAttribute("src") ?? "").startsWith(PIXEL_PREFIX)) image.remove();
  }
  for (const anchor of body.querySelectorAll<HTMLAnchorElement>("a[href]")) {
    const href = anchor.getAttribute("href") ?? "";
    if (href.startsWith(LINK_PREFIX) && originals[href]) anchor.setAttribute("href", originals[href]);
  }
}

export function hasTracking(body: HTMLElement): boolean {
  return [...body.querySelectorAll("img")].some((image) =>
    (image.getAttribute("src") ?? "").startsWith(PIXEL_PREFIX),
  );
}

/**
 * Our pixels in a message the user is reading. Gmail serves images through its own proxy and
 * keeps the original address after a "#", so the address is matched anywhere in `src`.
 */
export function findOwnPixels(root: ParentNode): { image: HTMLImageElement; token: string }[] {
  const found: { image: HTMLImageElement; token: string }[] = [];
  for (const image of root.querySelectorAll<HTMLImageElement>("img")) {
    const src = image.getAttribute("src") ?? "";
    const at = src.indexOf(PIXEL_PREFIX);
    if (at === -1) continue;
    const token = src.slice(at + API_BASE.length).match(PIXEL_TOKEN)?.[1];
    if (token) found.push({ image, token });
  }
  return found;
}
