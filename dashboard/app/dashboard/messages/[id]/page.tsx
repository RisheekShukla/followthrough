import Link from "next/link";
import { notFound } from "next/navigation";

import { LocalTime } from "@/components/LocalTime";
import { MineButton } from "@/components/MineButton";
import { OutcomePicker } from "@/components/OutcomePicker";
import { PlacesCard } from "@/components/PlacesCard";
import { ReminderControl } from "@/components/ReminderControl";
import { StateBadge } from "@/components/StateBadge";
import { apiGet, NotFound, type Timeline } from "@/lib/api";
import { eventTitle, reasonText, shortUrl, STATE_INFO } from "@/lib/labels";
import { flag, placeName } from "@/lib/places";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function MessagePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!UUID.test(id)) notFound();
  let data: Timeline;
  try {
    data = await apiGet<Timeline>(`/v1/messages/${id}/timeline`);
  } catch (error) {
    if (error instanceof NotFound) notFound();
    throw error;
  }
  const { message, events, places, hidden_opens: hiddenOpens } = data;
  const hidden = events.filter((event) => !event.counted).length;

  return (
    <div className="space-y-6">
      <Link href="/dashboard/messages" className="text-sm text-accent underline">
        All messages
      </Link>

      <header>
        <h1 className="break-words text-xl font-semibold">{message.subject || "(no subject)"}</h1>
        <p className="mt-1 break-words text-sm text-muted">
          To {message.recipient ?? "unknown"} · sent <LocalTime iso={message.sent_at} />
          {message.send_inferred && " (send time estimated)"}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1">
          <StateBadge state={message.state} />
          <span className="text-sm text-muted">{STATE_INFO[message.state].meaning}</span>
        </div>
      </header>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section aria-labelledby="timeline-heading" className="min-w-0">
          <h2 id="timeline-heading" className="font-semibold">
            Timeline
          </h2>
          <ol className="mt-3 divide-y divide-line rounded-lg border border-line bg-surface">
            <li className="px-4 py-3">
              <p className="font-medium">Sent</p>
              <p className="text-sm text-muted">
                <LocalTime iso={message.sent_at} format="seconds" /> ·{" "}
                {message.links === 0
                  ? "no tracked links"
                  : `${message.links} tracked ${message.links === 1 ? "link" : "links"}`}
              </p>
            </li>
            {events.map((event) => (
              <li key={event.id} className={`px-4 py-3 ${event.counted ? "" : "bg-paper/60"}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className={event.counted ? "font-medium" : "text-muted"}>
                    {eventTitle(event.type, event.counted)}
                  </p>
                  {event.counted && (event.type === "open" || event.type === "click") && (
                    <MineButton messageId={message.id} eventId={event.id} />
                  )}
                </div>
                <p className="text-sm text-muted">
                  <LocalTime iso={event.occurred_at} format="seconds" />
                  {event.reason && ` · ${reasonText(event.reason)}`}
                </p>
                {event.country && (
                  <p className="mt-0.5 text-sm text-muted">
                    <span aria-hidden="true">{flag(event.country)} </span>
                    {placeName(event.country, event.region)}
                  </p>
                )}
                {event.location_hidden && (
                  <p className="mt-0.5 text-sm text-muted">Location hidden by the mail provider</p>
                )}
                {event.link_url && (
                  <p className="mt-0.5 truncate text-sm text-muted" title={event.link_url}>
                    Link: {shortUrl(event.link_url)}
                  </p>
                )}
              </li>
            ))}
          </ol>
          <p className="mt-2 text-sm text-muted">
            {events.length === 0
              ? "Nothing has happened to this email yet."
              : hidden > 0
                ? `${hidden} of ${events.length} entries are not counted, because they do not look like the recipient.`
                : "Every entry here is counted."}
          </p>
        </section>

        <aside className="space-y-6">
          <PlacesCard places={places} hiddenOpens={hiddenOpens} scope="email" />
          <section aria-labelledby="outcome-heading" className="rounded-lg border border-line bg-surface p-4">
            <h2 id="outcome-heading" className="font-semibold">
              What came of it?
            </h2>
            <div className="mt-3">
              <OutcomePicker id={message.id} current={message.outcome} />
            </div>
          </section>
          <section aria-labelledby="reminder-heading" className="rounded-lg border border-line bg-surface p-4">
            <h2 id="reminder-heading" className="font-semibold">
              Follow-up reminder
            </h2>
            <div className="mt-3">
              <ReminderControl id={message.id} reminder={message.reminder} />
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}
