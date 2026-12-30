/** What the popup shows about recent emails. Kept free of browser APIs so it can be tested. */

export type MessageState = "full_signal" | "engaged_without_open" | "open_only" | "no_signal";

export interface Ratio {
  count: number;
  out_of: number;
}

export interface LatestMessage {
  id: string;
  subject: string | null;
  recipient: string | null;
  sent_at: string;
  state: MessageState;
}

export interface Summary {
  days: number;
  sent: number;
  opened: Ratio;
  clicked: Ratio;
  replied: Ratio;
  followUpsDue: number;
  latest: LatestMessage[];
}

/** The same names the dashboard uses, so the two never disagree. */
export const STATE_LABEL: Record<MessageState, string> = {
  full_signal: "Opened and engaged",
  engaged_without_open: "Engaged, no open seen",
  open_only: "Opened only",
  no_signal: "No signal yet",
};

/** Share of a ring to fill, from 0 to 1. Nothing to count against gives an empty ring. */
export function share(ratio: Ratio): number {
  if (ratio.out_of <= 0) return 0;
  return Math.min(1, Math.max(0, ratio.count / ratio.out_of));
}

export function percentText(ratio: Ratio): string {
  return ratio.out_of <= 0 ? "–" : `${Math.round(share(ratio) * 100)}%`;
}

/** "5 of 12", or what is missing when there is nothing to count against. */
export function ratioText(ratio: Ratio, empty: string): string {
  return ratio.out_of <= 0 ? empty : `${ratio.count} of ${ratio.out_of}`;
}

export function ago(iso: string, now: Date = new Date()): string {
  const seconds = Math.max(0, Math.floor((now.getTime() - new Date(iso).getTime()) / 1000));
  if (Number.isNaN(seconds)) return "";
  if (seconds < 60) return "now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d`;
  return `${Math.floor(days / 7)}w`;
}

export function followUpText(count: number): string {
  return count === 1 ? "1 email needs a follow-up" : `${count} emails need a follow-up`;
}
