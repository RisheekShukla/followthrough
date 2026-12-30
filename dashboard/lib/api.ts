// Server-side access to the API. The session token lives in an httpOnly cookie on this site
// and is only ever read here, on the server.

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import type { OutcomeType, State } from "./labels";
import type { Place } from "./places";
import type { Day } from "./series";

export const SESSION_COOKIE = "sid";
export const API_INTERNAL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
// Where the browser is sent to sign in with Google (the API's public address).
export const API_PUBLIC = process.env.API_PUBLIC_URL ?? "http://localhost:8000";

export type Reminder = { due_at: string; completed_at: string | null };

export type Message = {
  id: string;
  subject: string | null;
  recipient: string | null;
  sent_at: string;
  send_inferred: boolean;
  state: State;
  opens: number;
  clicks: number;
  links: number;
  last_activity_at: string | null;
  outcome: OutcomeType | null;
  reminder: Reminder | null;
};

export type MessageList = { items: Message[]; total: number; limit: number; offset: number };

export type TimelineEvent = {
  id: string;
  type: string;
  occurred_at: string;
  classification: string;
  reason: string | null;
  counted: boolean;
  link_url: string | null;
  country: string | null;
  region: string | null;
  location_hidden: boolean;
};

export type Timeline = {
  message: Message;
  events: TimelineEvent[];
  places: Place[];
  hidden_opens: number;
};

export type Ratio = { count: number; out_of: number };

export type Overview = {
  days: number;
  sent: number;
  states: Record<State, number>;
  opened: Ratio;
  clicked: Ratio;
  replied: Ratio;
  outcomes: Record<OutcomeType, number>;
  follow_ups_due: number;
  follow_ups_upcoming: number;
  daily: Day[];
  places: Place[];
  hidden_opens: number;
};

export type Me = { email: string; gmail_connected: boolean };

export class NotFound extends Error {}

/** GET from the API as the signed-in user. Sends the visitor to /login when not signed in. */
export async function apiGet<T>(path: string): Promise<T> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) redirect("/login");
  const response = await fetch(`${API_INTERNAL}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (response.status === 401) redirect("/login?expired=1");
  if (response.status === 404) throw new NotFound(path);
  if (!response.ok) throw new Error(`API ${response.status} for ${path}`);
  return (await response.json()) as T;
}

export type Account = {
  email: string;
  plan: string;
  usage: { used: number; limit: number; period_start: string };
  tracking_disabled: boolean;
  gmail: { address: string; connected: boolean }[];
};

export type Suppression = {
  id: string;
  kind: "address" | "domain";
  value: string;
  created_at: string;
};
