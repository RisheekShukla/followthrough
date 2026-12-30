import Link from "next/link";

import { MessageTable } from "@/components/MessageTable";
import { apiGet, type MessageList } from "@/lib/api";
import { STATE_INFO, STATES, type State } from "@/lib/labels";

const PAGE_SIZE = 25;

function href(params: { state?: string; followUp?: boolean; page?: number }): string {
  const query = new URLSearchParams();
  if (params.state) query.set("state", params.state);
  if (params.followUp) query.set("follow_up", "1");
  if (params.page && params.page > 1) query.set("page", String(params.page));
  const text = query.toString();
  return text ? `/dashboard/messages?${text}` : "/dashboard/messages";
}

function Chip({ to, active, label }: { to: string; active: boolean; label: string }) {
  return (
    <Link
      href={to}
      aria-current={active ? "true" : undefined}
      className={`whitespace-nowrap rounded-full border px-3 py-1 text-sm ${
        active ? "border-ink bg-ink text-paper" : "border-line bg-surface text-muted hover:text-ink"
      }`}
    >
      {label}
    </Link>
  );
}

export default async function MessagesPage({
  searchParams,
}: {
  searchParams: Promise<{ state?: string; follow_up?: string; page?: string }>;
}) {
  const params = await searchParams;
  const state = STATES.includes(params.state as State) ? (params.state as State) : undefined;
  const followUp = params.follow_up === "1";
  const page = Math.max(1, Math.floor(Number(params.page)) || 1);

  const query = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String((page - 1) * PAGE_SIZE),
  });
  if (state) query.set("state", state);
  if (followUp) query.set("follow_up", "true");
  const list = await apiGet<MessageList>(`/v1/messages?${query}`);
  const pages = Math.max(1, Math.ceil(list.total / PAGE_SIZE));
  const first = list.total === 0 ? 0 : list.offset + 1;
  const last = list.offset + list.items.length;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Messages</h1>
      <nav aria-label="Filter" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
        <Chip to="/dashboard/messages" active={!state && !followUp} label="All" />
        {STATES.map((name) => (
          <Chip
            key={name}
            to={href({ state: name })}
            active={state === name && !followUp}
            label={STATE_INFO[name].label}
          />
        ))}
        <Chip to={href({ followUp: true })} active={followUp} label="Follow-ups" />
      </nav>

      {list.items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line bg-surface p-8 text-center">
          <p className="font-medium">
            {state || followUp ? "No emails match this filter" : "No tracked emails sent yet"}
          </p>
          <p className="mt-1 text-sm text-muted">
            {state || followUp ? (
              <Link href="/dashboard/messages" className="text-accent underline">
                Show all emails
              </Link>
            ) : (
              "Turn tracking on in a Gmail compose window and send an email."
            )}
          </p>
        </div>
      ) : (
        <>
          <MessageTable messages={list.items} />
          <div className="flex items-center justify-between text-sm text-muted">
            <span className="tabular-nums">
              {first}–{last} of {list.total}
            </span>
            <span className="flex gap-2">
              {page > 1 && (
                <Link
                  href={href({ state, followUp, page: page - 1 })}
                  className="rounded border border-line bg-surface px-3 py-1 hover:text-ink"
                >
                  Newer
                </Link>
              )}
              {page < pages && (
                <Link
                  href={href({ state, followUp, page: page + 1 })}
                  className="rounded border border-line bg-surface px-3 py-1 hover:text-ink"
                >
                  Older
                </Link>
              )}
            </span>
          </div>
        </>
      )}
    </div>
  );
}
