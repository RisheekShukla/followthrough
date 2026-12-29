// Plain-English wording for everything the API returns as a code.

export type State = "full_signal" | "engaged_without_open" | "open_only" | "no_signal";
export type OutcomeType = "pending_followup" | "replied" | "meeting_booked" | "won" | "lost";

export const STATES: State[] = ["full_signal", "engaged_without_open", "open_only", "no_signal"];
export const OUTCOMES: OutcomeType[] = [
  "pending_followup",
  "replied",
  "meeting_booked",
  "won",
  "lost",
];

export const STATE_INFO: Record<State, { label: string; meaning: string }> = {
  full_signal: {
    label: "Opened and engaged",
    meaning: "The email was opened, and the recipient also clicked a link or replied.",
  },
  engaged_without_open: {
    label: "Engaged, no open seen",
    meaning:
      "The recipient clicked a link or replied, but no open was seen. Their mail app probably blocks images.",
  },
  open_only: {
    label: "Opened only",
    meaning: "The email was opened, with no click or reply yet. A good one to follow up.",
  },
  no_signal: {
    label: "No signal yet",
    meaning:
      "No open, click or reply from a person so far. This does not prove the email went unread.",
  },
};

export const OUTCOME_LABEL: Record<OutcomeType, string> = {
  pending_followup: "Needs follow-up",
  replied: "Replied",
  meeting_booked: "Meeting booked",
  won: "Won",
  lost: "Lost",
};

const REASONS: Record<string, string> = {
  gmail_image_proxy: "Opened in Gmail",
  yahoo_image_proxy: "Opened in Yahoo Mail",
  outlook_client: "Opened in Outlook",
  mail_client_fetch: "Opened in a mail app or browser",
  browser_navigation: "Clicked in a browser",
  soon_after_send:
    "Within a minute of sending. Often Google checking the image by itself, so it is not counted.",
  unrecognised_client: "Came from an app we do not recognise, so it is not counted.",
  no_navigation_metadata: "Could not confirm a person clicked, so it is not counted.",
  cloud_network:
    "Came from a cloud data centre. Usually a mail security service testing the link, so it is not counted.",
  apple_mail_privacy_protection:
    "Apple Mail loads images by itself, whether or not the email is read.",
  automation_user_agent: "A security scanner or bot, not a person.",
  missing_user_agent: "An automated request, not a person.",
  not_a_navigation: "A program fetched the link without opening it in a browser.",
  prefetch: "A browser or app loaded this ahead of time, not a person.",
  too_soon_after_send: "Seconds after sending. Almost always a security scanner testing the link.",
  sender_view: "You were looking at your own email.",
  marked_by_sender: "You marked this as yourself.",
};

const EVENT_NAME: Record<string, string> = {
  open: "Open",
  click: "Link click",
  reply: "Reply",
  bounce: "Delivery failed",
};

export function eventTitle(type: string, counted: boolean): string {
  const name = EVENT_NAME[type] ?? type;
  return counted ? name : `${name} (not counted)`;
}

export function reasonText(reason: string | null): string {
  if (!reason) return "";
  return REASONS[reason] ?? reason.replaceAll("_", " ");
}

/** "6 of 14" — a count is never shown without what it is out of. */
export function ratioText(count: number, outOf: number): string {
  return `${count} of ${outOf}`;
}

export function percent(count: number, outOf: number): number | null {
  return outOf > 0 ? Math.round((count / outOf) * 100) : null;
}

/** Keep a link readable in a narrow column without hiding where it goes. */
export function shortUrl(url: string, max = 60): string {
  const plain = url.replace(/^https?:\/\//, "").replace(/\/$/, "");
  return plain.length > max ? `${plain.slice(0, max - 1)}…` : plain;
}
