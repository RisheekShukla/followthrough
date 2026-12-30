"use client";

import { useState } from "react";

import { change } from "@/lib/client";

import { useAction } from "./useAction";

/** "That was me": stops one open or click from counting. Asks once, since it cannot be undone. */
export function MineButton({ messageId, eventId }: { messageId: string; eventId: string }) {
  const { run, busy, error } = useAction();
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <button
        type="button"
        onClick={() => setAsking(true)}
        className="rounded border border-line bg-surface px-2 py-0.5 text-sm text-muted hover:text-ink"
      >
        That was me
      </button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2 text-sm">
      <span>Stop counting this? It cannot be undone.</span>
      <button
        type="button"
        disabled={busy}
        onClick={() => run(() => change("POST", `/messages/${messageId}/events/${eventId}/mine`))}
        className="rounded bg-ink px-2 py-0.5 text-paper disabled:opacity-60"
      >
        Yes, it was me
      </button>
      <button
        type="button"
        disabled={busy}
        onClick={() => setAsking(false)}
        className="rounded border border-line bg-surface px-2 py-0.5 text-muted hover:text-ink"
      >
        Cancel
      </button>
      {error && (
        <span role="alert" className="text-danger">
          {error}
        </span>
      )}
    </span>
  );
}
