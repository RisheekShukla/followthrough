"use client";

import { useState } from "react";

import { change } from "@/lib/client";

import { useAction } from "./useAction";

const QUIET = "rounded border border-line bg-surface px-3 py-1.5 text-sm hover:bg-paper disabled:opacity-60";

export function DisconnectGmail() {
  const { run, busy, error } = useAction();
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <button type="button" className={QUIET} onClick={() => setAsking(true)}>
        Disconnect Gmail
      </button>
    );
  }
  return (
    <div className="space-y-2 text-sm">
      <p>
        We will give up our Gmail access. Tracking keeps working, but copies in your Sent folder
        will no longer be cleaned, so opening your own sent emails may count as opens.
      </p>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={busy}
          className="rounded bg-ink px-3 py-1.5 text-paper disabled:opacity-60"
          onClick={async () => {
            if (await run(() => change("POST", "/account/gmail/disconnect"))) setAsking(false);
          }}
        >
          Yes, disconnect
        </button>
        <button type="button" disabled={busy} className={QUIET} onClick={() => setAsking(false)}>
          Cancel
        </button>
      </div>
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

export function DeleteAccount() {
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function remove(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await change("DELETE", "/account", { confirm: "DELETE" });
      await fetch("/auth/logout", { method: "POST" }).catch(() => undefined);
      window.location.assign("/login");
    } catch {
      setError("The account was not deleted. Please try again.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={remove} className="space-y-2 text-sm">
      <p>
        This permanently removes your tracked emails, their history, your do-not-track list and
        our Gmail access. Tracked links in emails you already sent will stop working. It cannot
        be undone.
      </p>
      <label className="block">
        <span className="text-muted">Type DELETE to confirm</span>
        <input
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          autoComplete="off"
          className="mt-1 block w-40 rounded border border-line bg-surface px-2 py-1.5"
        />
      </label>
      <button
        type="submit"
        disabled={busy || typed !== "DELETE"}
        className="rounded bg-danger px-3 py-1.5 text-on-danger disabled:opacity-50"
      >
        Delete my account
      </button>
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
    </form>
  );
}
