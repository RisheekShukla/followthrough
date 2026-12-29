/** Facts the public pages share, so a price or limit is written in one place only. */

export const FREE_SENDS = 100;
export const PRO_SENDS = 5000;

/** Where people write to us. Set CONTACT_EMAIL on the server; unset until we have a domain. */
export function contactEmail(): string | null {
  const value = (process.env.CONTACT_EMAIL ?? "").trim();
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value) ? value : null;
}

export type Plan = {
  name: string;
  price: string;
  per: string;
  tagline: string;
  available: boolean;
  /** Works today. */
  now: string[];
  /** Not built yet. Shown as planned, never as a promise of a date. */
  planned: string[];
};

export const PLANS: Plan[] = [
  {
    name: "Free",
    price: "$0",
    per: "forever",
    tagline: "Everything in the beta.",
    available: true,
    now: [
      `${FREE_SENDS} tracked emails a month`,
      "Real opens and clicks only",
      "Dashboard and timelines",
      "Do-not-track list",
      "Delete everything, any time",
    ],
    planned: [],
  },
  {
    name: "Pro",
    price: "$4.99",
    per: "a month",
    tagline: "For people who live in their inbox.",
    available: false,
    now: [],
    planned: [
      `${PRO_SENDS.toLocaleString("en-US")} tracked emails a month`,
      "90 days of history",
      "CSV export",
      "Reply detection",
    ],
  },
  {
    name: "Business",
    price: "$12.99",
    per: "per user, a month",
    tagline: "For sales teams.",
    available: false,
    now: [],
    planned: ["Team workspaces", "Your own tracking domain", "Campaigns", "API and webhooks"],
  },
];
