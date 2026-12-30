import Link from "next/link";
import type { ReactNode } from "react";

import { Hint } from "@/components/Hint";
import { LocalTime } from "@/components/LocalTime";
import { PlacesCard } from "@/components/PlacesCard";
import { STATE_COLOR, StateBadge } from "@/components/StateBadge";
import { Ring, Sparkline } from "@/components/charts/Mini";
import { StateDonut } from "@/components/charts/StateDonut";
import { TrendChart } from "@/components/charts/TrendChart";
import { apiGet, type Message, type MessageList, type Overview, type Ratio } from "@/lib/api";
import { percent, ratioText, STATE_INFO, STATES } from "@/lib/labels";
import { chartPoints, isWeekly, TREND_SERIES } from "@/lib/series";

const PERIODS = [7, 30, 90];
const CARD = "rounded-xl border border-line bg-surface shadow-sm";

function Kpi({
  label,
  hint,
  value,
  detail,
  children,
}: {
  label: string;
  hint?: string;
  value: string;
  detail: string;
  children: ReactNode;
}) {
  return (
    <div className={`${CARD} flex items-center justify-between gap-3 p-4`}>
      <div className="min-w-0">
        <p className="flex items-center gap-1.5 text-sm text-muted">
          {label}
          {hint && <Hint text={hint} />}
        </p>
        <p className="mt-1 text-3xl font-semibold tabular-nums tracking-tight">{value}</p>
        <p className="mt-0.5 truncate text-xs tabular-nums text-muted">{detail}</p>
      </div>
      {children}
    </div>
  );
}

function RatioKpi({
  label,
  hint,
  ratio,
  empty,
}: {
  label: string;
  hint: string;
  ratio: Ratio;
  empty: string;
}) {
  const share = percent(ratio.count, ratio.out_of);
  return (
    <Kpi
      label={label}
      hint={hint}
      value={share === null ? "–" : `${share}%`}
      detail={share === null ? empty : ratioText(ratio.count, ratio.out_of)}
    >
      <Ring share={share} />
    </Kpi>
  );
}

function Eye() {
  return (
    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
      <path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8Z" />
      <circle cx="8" cy="8" r="1.75" />
    </svg>
  );
}

function Chain() {
  return (
    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden="true">
      <path d="M6.75 9.25a3 3 0 0 0 4.240 0l2-2a3 3 0 0 0-4.240-4.240l-.75.75" />
      <path d="M9.25 6.75a3 3 0 0 0-4.240 0l-2 2a3 3 0 0 0 4.240 4.240l.75-.75" />
    </svg>
  );
}

function LatestRow({ message }: { message: Message }) {
  return (
    <li>
      <Link
        href={`/dashboard/messages/${message.id}`}
        className="flex items-center gap-3 px-4 py-2.5 hover:bg-paper"
      >
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium">
            {message.subject || "(no subject)"}
          </span>
          <span className="block truncate text-xs text-muted">
            {message.recipient ?? "unknown"} · <LocalTime iso={message.sent_at} />
          </span>
        </span>
        <span className="max-sm:hidden">
          <StateBadge state={message.state} />
        </span>
        <span className="flex w-20 shrink-0 items-center justify-end gap-3 text-xs tabular-nums text-muted">
          <span className="flex items-center gap-1" title="Opens by the recipient">
            <Eye />
            {message.opens}
            <span className="sr-only"> opens</span>
          </span>
          <span className="flex items-center gap-1" title="Link clicks by the recipient">
            <Chain />
            {message.links > 0 ? message.clicks : "–"}
            <span className="sr-only">{message.links > 0 ? " clicks" : " (no tracked links)"}</span>
          </span>
        </span>
      </Link>
    </li>
  );
}

export default async function OverviewPage({
  searchParams,
}: {
  searchParams: Promise<{ days?: string }>;
}) {
  const requested = Number((await searchParams).days);
  const days = PERIODS.includes(requested) ? requested : 30;
  const [overview, recent, reminders] = await Promise.all([
    apiGet<Overview>(`/v1/analytics/overview?days=${days}`),
    apiGet<MessageList>("/v1/messages?limit=6"),
    apiGet<MessageList>("/v1/messages?follow_up=1&limit=4"),
  ]);
  const followUps = overview.follow_ups_due + overview.follow_ups_upcoming;
  const weekly = isWeekly(days);
  const points = chartPoints(overview.daily, days);
  const slices = STATES.map((state) => ({
    name: STATE_INFO[state].label,
    value: overview.states[state],
    color: STATE_COLOR[state],
  }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold tracking-tight">Overview</h1>
        <nav
          aria-label="Period"
          className="flex gap-0.5 rounded-lg border border-line bg-surface p-0.5 text-sm shadow-sm"
        >
          {PERIODS.map((period) => (
            <Link
              key={period}
              href={period === 30 ? "/dashboard" : `/dashboard?days=${period}`}
              aria-current={period === days ? "true" : undefined}
              className={`rounded-md px-3 py-1 ${
                period === days
                  ? "bg-accent font-medium text-on-accent"
                  : "text-muted hover:text-ink"
              }`}
            >
              {period} days
            </Link>
          ))}
        </nav>
      </div>

      {overview.sent === 0 ? (
        <div className={`${CARD} border-dashed p-10 text-center`}>
          <p className="font-medium">No tracked emails sent in the last {days} days</p>
          <p className="mt-1 text-sm text-muted">
            Turn tracking on in a Gmail compose window and send an email. It will show up here.
          </p>
        </div>
      ) : (
        <>
          <section aria-label="Key numbers" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Kpi label="Sent" value={String(overview.sent)} detail={`in ${days} days`}>
              <Sparkline values={points.map((point) => point.sent)} />
            </Kpi>
            <RatioKpi
              label="Opened"
              hint="Sent emails that a real person opened. Automatic image loads and your own views are left out."
              ratio={overview.opened}
              empty="nothing sent"
            />
            <RatioKpi
              label="Clicked"
              hint="Counted only out of emails that had a tracked link. Security scanners are left out."
              ratio={overview.clicked}
              empty="no tracked links"
            />
            <RatioKpi
              label="Replied"
              hint="Emails you marked as replied, meeting booked, won or lost. Replies are not detected automatically yet."
              ratio={overview.replied}
              empty="nothing sent"
            />
          </section>

          <div className="grid gap-3 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
            <section aria-labelledby="trend-heading" className={`${CARD} p-4`}>
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                <h2 id="trend-heading" className="flex items-center gap-1.5 font-semibold">
                  Engagement over time
                  <Hint
                    text={`Each point is the emails sent that ${weekly ? "week" : "day"} (UTC), and how many of them were opened or clicked since. Only activity from a real person is counted.`}
                  />
                </h2>
                <ul className="flex gap-4 text-xs text-muted">
                  {TREND_SERIES.map((series) => (
                    <li key={series.key} className="flex items-center gap-1.5">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ background: series.color }}
                        aria-hidden="true"
                      />
                      {series.name}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-3">
                <TrendChart points={points} weekly={weekly} />
              </div>
              <table className="sr-only">
                <caption>Emails sent per {weekly ? "week" : "day"} and what became of them</caption>
                <thead>
                  <tr>
                    <th>{weekly ? "Week of" : "Day"}</th>
                    <th>Sent</th>
                    <th>Opened</th>
                    <th>Clicked</th>
                  </tr>
                </thead>
                <tbody>
                  {points.map((point) => (
                    <tr key={point.date}>
                      <th>{point.label}</th>
                      <td>{point.sent}</td>
                      <td>{point.opened}</td>
                      <td>{point.clicked}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <section aria-labelledby="states-heading" className={`${CARD} p-4`}>
              <h2 id="states-heading" className="flex items-center gap-1.5 font-semibold">
                Where your emails stand
                <Hint
                  align="right"
                  text="Only activity from a real person is counted. Scanners, automatic image checks and your own views appear in each email's timeline but not in these numbers."
                />
              </h2>
              <div className="mt-3 flex flex-wrap items-center justify-center gap-x-6 gap-y-3">
                <StateDonut slices={slices} total={overview.sent} />
                <ul className="min-w-[11rem] flex-1 text-sm">
                  {STATES.map((state) => (
                    <li key={state} className="flex items-center gap-1">
                      <Link
                        href={`/dashboard/messages?state=${state}`}
                        className="-mx-2 flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-1.5 hover:bg-paper"
                      >
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ background: STATE_COLOR[state] }}
                          aria-hidden="true"
                        />
                        <span className="truncate">{STATE_INFO[state].label}</span>
                        <span className="ml-auto pl-2 font-semibold tabular-nums">
                          {overview.states[state]}
                        </span>
                      </Link>
                      <Hint align="right" text={STATE_INFO[state].meaning} />
                    </li>
                  ))}
                </ul>
              </div>
            </section>
          </div>

          <PlacesCard places={overview.places} hiddenOpens={overview.hidden_opens} scope="period" />
        </>
      )}

      <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        <section aria-labelledby="recent-heading" className={`${CARD} overflow-hidden`}>
          <div className="flex items-baseline justify-between px-4 pt-4">
            <h2 id="recent-heading" className="font-semibold">
              Latest emails
            </h2>
            {recent.total > 0 && (
              <Link href="/dashboard/messages" className="text-sm text-accent hover:underline">
                All {recent.total} →
              </Link>
            )}
          </div>
          {recent.items.length === 0 ? (
            <p className="px-4 pb-4 pt-1 text-sm text-muted">Nothing sent yet.</p>
          ) : (
            <ul className="mt-2 divide-y divide-line border-t border-line">
              {recent.items.map((message) => (
                <LatestRow key={message.id} message={message} />
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="follow-heading" className={`${CARD} overflow-hidden`}>
          <div className="flex items-baseline justify-between px-4 pt-4">
            <h2 id="follow-heading" className="flex items-center gap-1.5 font-semibold">
              Follow-ups
              <Hint text="Reminders you set on an email. They appear here only; no email or notification is sent." />
            </h2>
            {followUps > 0 && (
              <Link
                href="/dashboard/messages?follow_up=1"
                className="text-sm text-accent hover:underline"
              >
                All {followUps} →
              </Link>
            )}
          </div>
          {followUps === 0 ? (
            <p className="px-4 pb-4 pt-1 text-sm text-muted">
              None set. Open an email to add one.
            </p>
          ) : (
            <>
              <div className="flex gap-2 px-4 pt-2 text-xs">
                <span
                  className={`rounded-full px-2 py-0.5 font-medium ring-1 ring-inset ${
                    overview.follow_ups_due > 0
                      ? "bg-danger-soft text-danger ring-danger-line"
                      : "bg-paper text-muted ring-line"
                  }`}
                >
                  {overview.follow_ups_due} due now
                </span>
                <span className="rounded-full bg-paper px-2 py-0.5 font-medium text-muted ring-1 ring-inset ring-line">
                  {overview.follow_ups_upcoming} coming up
                </span>
              </div>
              <ul className="mt-3 divide-y divide-line border-t border-line">
                {reminders.items
                  .filter((message) => message.reminder && !message.reminder.completed_at)
                  .map((message) => (
                    <li key={message.id}>
                      <Link
                        href={`/dashboard/messages/${message.id}`}
                        className="flex items-center justify-between gap-3 px-4 py-2.5 hover:bg-paper"
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium">
                            {message.subject || "(no subject)"}
                          </span>
                          <span className="block truncate text-xs text-muted">
                            {message.recipient ?? "unknown"}
                          </span>
                        </span>
                        <span className="shrink-0 text-xs text-muted">
                          <LocalTime iso={message.reminder!.due_at} format="date" />
                        </span>
                      </Link>
                    </li>
                  ))}
              </ul>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
