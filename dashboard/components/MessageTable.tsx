import Link from "next/link";

import type { Message } from "@/lib/api";
import { OUTCOME_LABEL } from "@/lib/labels";

import { LocalTime } from "./LocalTime";
import { StateBadge } from "./StateBadge";

function Counts({ message }: { message: Message }) {
  const clicks = message.links > 0 ? `${message.clicks}` : "no links";
  return (
    <span className="tabular-nums text-muted">
      {message.opens} {message.opens === 1 ? "open" : "opens"} ·{" "}
      {message.links > 0 ? `${clicks} ${message.clicks === 1 ? "click" : "clicks"}` : clicks}
    </span>
  );
}

/** A list on small screens and a table-like grid on wide ones, from the same markup. */
export function MessageTable({ messages }: { messages: Message[] }) {
  return (
    <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface">
      {messages.map((message) => (
        <li key={message.id}>
          <Link
            href={`/dashboard/messages/${message.id}`}
            className="grid gap-x-4 gap-y-1 px-4 py-3 hover:bg-paper sm:grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1.6fr)_9rem_11rem_9rem]"
          >
            <span className="min-w-0">
              <span className="block truncate font-medium">
                {message.subject || "(no subject)"}
              </span>
              <span className="block truncate text-sm text-muted">
                To {message.recipient ?? "unknown"} · <LocalTime iso={message.sent_at} />
              </span>
            </span>
            <span className="self-center">
              <StateBadge state={message.state} />
            </span>
            <span className="self-center text-sm">
              <Counts message={message} />
            </span>
            <span className="self-center text-sm text-muted">
              {message.outcome ? OUTCOME_LABEL[message.outcome] : ""}
              {message.reminder && !message.reminder.completed_at && (
                <span className="block">
                  Follow up <LocalTime iso={message.reminder.due_at} format="date" />
                </span>
              )}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
