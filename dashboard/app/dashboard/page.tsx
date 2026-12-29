import Link from "next/link";

import { MessageTable } from "@/components/MessageTable";
import { STATE_STYLE } from "@/components/StateBadge";
import { apiGet, type MessageList, type Overview, type Ratio } from "@/lib/api";
import { percent, ratioText, STATE_INFO, STATES } from "@/lib/labels";

const PERIODS = [7, 30, 90];

function Tile({ label, ratio, of }: { label: string; ratio: Ratio; of: string }) {
  const share = percent(ratio.count, ratio.out_of);
  return (
    <div className="rounded-lg border border-line bg-white p-4">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">
        {ratioText(ratio.count, ratio.out_of)}
      </p>
      <p className="mt-1 text-sm text-muted">
        {of}
        {share !== null && ` · ${share}%`}
      </p>
    </div>
  );
}

export default async function OverviewPage({
  searchParams,
}: {
  searchParams: Promise<{ days?: string }>;
}) {
  const requested = Number((await searchParams).days);
  const days = PERIODS.includes(requested) ? requested : 30;
  const [overview, recent] = await Promise.all([
    apiGet<Overview>(`/v1/analytics/overview?days=${days}`),
    apiGet<MessageList>("/v1/messages?limit=5"),
  ]);
  const followUps = overview.follow_ups_due + overview.follow_ups_upcoming;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">Overview</h1>
        <nav aria-label="Period" className="flex gap-1 rounded-md border border-line bg-white p-0.5 text-sm">
          {PERIODS.map((period) => (
            <Link
              key={period}
              href={period === 30 ? "/dashboard" : `/dashboard?days=${period}`}
              aria-current={period === days ? "true" : undefined}
              className={`rounded px-2.5 py-1 ${
                period === days ? "bg-ink text-white" : "text-muted hover:text-ink"
              }`}
            >
              Last {period} days
            </Link>
          ))}
        </nav>
      </div>

      {overview.sent === 0 ? (
        <div className="rounded-lg border border-dashed border-line bg-white p-8 text-center">
          <p className="font-medium">No tracked emails sent in the last {days} days</p>
          <p className="mt-1 text-sm text-muted">
            Turn tracking on in a Gmail compose window and send an email. It will show up here.
          </p>
        </div>
      ) : (
        <>
          <section aria-label="Key numbers" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-line bg-white p-4">
              <p className="text-sm text-muted">Tracked emails sent</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums">{overview.sent}</p>
              <p className="mt-1 text-sm text-muted">in the last {days} days</p>
            </div>
            <Tile label="Opened" ratio={overview.opened} of="sent emails" />
            <Tile label="Link clicked" ratio={overview.clicked} of="emails with a tracked link" />
            <Tile label="Replied (marked by you)" ratio={overview.replied} of="sent emails" />
          </section>

          <section aria-labelledby="states-heading">
            <h2 id="states-heading" className="font-semibold">
              Where your {overview.sent} emails stand
            </h2>
            <ul className="mt-3 divide-y divide-line rounded-lg border border-line bg-white">
              {STATES.map((state) => {
                const count = overview.states[state];
                const share = percent(count, overview.sent) ?? 0;
                return (
                  <li key={state}>
                    <Link
                      href={`/dashboard/messages?state=${state}`}
                      className="grid gap-x-4 gap-y-1 px-4 py-3 hover:bg-paper sm:grid-cols-[13rem_minmax(0,1fr)_5rem]"
                    >
                      <span className="font-medium">{STATE_INFO[state].label}</span>
                      <span className="min-w-0">
                        <span className="block h-2 overflow-hidden rounded-full bg-paper" aria-hidden="true">
                          <span
                            className={`block h-full rounded-full ${STATE_STYLE[state].bar}`}
                            style={{ width: `${share}%` }}
                          />
                        </span>
                        <span className="mt-1 block text-sm text-muted">
                          {STATE_INFO[state].meaning}
                        </span>
                      </span>
                      <span className="text-sm tabular-nums sm:text-right">
                        {ratioText(count, overview.sent)}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
            <p className="mt-2 text-sm text-muted">
              Only activity from a real person is counted. Scanners, automatic image checks and your
              own views are shown in each email&apos;s timeline but left out of these numbers.
            </p>
          </section>
        </>
      )}

      <section aria-labelledby="follow-heading" className="rounded-lg border border-line bg-white p-4">
        <h2 id="follow-heading" className="font-semibold">
          Follow-ups
        </h2>
        {followUps === 0 ? (
          <p className="mt-1 text-sm text-muted">
            No reminders set. Open an email and pick a follow-up date to add one.
          </p>
        ) : (
          <p className="mt-1 text-sm">
            <span className={overview.follow_ups_due > 0 ? "font-medium text-red-700" : ""}>
              {overview.follow_ups_due} due now
            </span>{" "}
            · {overview.follow_ups_upcoming} coming up ·{" "}
            <Link href="/dashboard/messages?follow_up=1" className="text-accent underline">
              See them
            </Link>
          </p>
        )}
      </section>

      {recent.items.length > 0 && (
        <section aria-labelledby="recent-heading">
          <div className="flex items-baseline justify-between">
            <h2 id="recent-heading" className="font-semibold">
              Latest emails
            </h2>
            <Link href="/dashboard/messages" className="text-sm text-accent underline">
              All {recent.total}
            </Link>
          </div>
          <div className="mt-3">
            <MessageTable messages={recent.items} />
          </div>
        </section>
      )}
    </div>
  );
}
