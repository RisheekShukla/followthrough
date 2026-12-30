"use client";

import { useState } from "react";

import type { Reminder } from "@/lib/api";
import { change } from "@/lib/client";

import { LocalTime } from "./LocalTime";
import { useAction } from "./useAction";

const BUTTON = "rounded border border-line bg-surface px-3 py-1 text-sm hover:bg-paper disabled:opacity-60";

export function ReminderControl({ id, reminder }: { id: string; reminder: Reminder | null }) {
  const { run, busy, error } = useAction();
  const [date, setDate] = useState("");
  const path = `/messages/${id}/reminder`;
  const open = reminder && !reminder.completed_at;

  function save() {
    if (!date) return;
    // 9 in the morning, in the visitor's own time zone, on the chosen day.
    const due = new Date(`${date}T09:00:00`);
    void run(() => change("PUT", path, { due_at: due.toISOString() })).then(() => setDate(""));
  }

  return (
    <div className="space-y-2">
      {reminder ? (
        <p className="text-sm">
          {open ? "Follow up on " : "Followed up (was due "}
          <LocalTime iso={reminder.due_at} format="date" />
          {open ? "" : ")"}
        </p>
      ) : (
        <p className="text-sm text-muted">No reminder set.</p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {open && (
          <button
            type="button"
            disabled={busy}
            className={BUTTON}
            onClick={() => run(() => change("PUT", path, { completed: true }))}
          >
            Mark done
          </button>
        )}
        {reminder && (
          <button
            type="button"
            disabled={busy}
            className={BUTTON}
            onClick={() => run(() => change("PUT", path, { due_at: null }))}
          >
            Remove
          </button>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <label className="text-sm text-muted" htmlFor="reminder-date">
          {reminder ? "Change date" : "Remind me on"}
        </label>
        <input
          id="reminder-date"
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
          className="rounded border border-line bg-surface px-2 py-1 text-sm"
        />
        <button type="button" disabled={busy || !date} className={BUTTON} onClick={save}>
          Save
        </button>
      </div>
      <p className="text-sm text-muted">
        Reminders appear in this dashboard only. No email or notification is sent.
      </p>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
