"use client";

import { useState } from "react";

import type { Suppression } from "@/lib/api";
import { change } from "@/lib/client";

import { useAction } from "./useAction";

export function SuppressionList({ items }: { items: Suppression[] }) {
  const { run, busy, error } = useAction();
  const [value, setValue] = useState("");

  async function add(event: React.FormEvent) {
    event.preventDefault();
    const entry = value.trim();
    if (!entry) return;
    if (await run(() => change("POST", "/suppressions", { value: entry }))) setValue("");
  }

  return (
    <div className="space-y-3">
      <form onSubmit={add} className="flex flex-wrap items-end gap-2">
        <label className="min-w-0 flex-1 text-sm">
          <span className="block text-muted">Email address or domain</span>
          <input
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="name@company.com or company.com"
            autoComplete="off"
            spellCheck={false}
            className="mt-1 w-full rounded border border-line bg-surface px-2 py-1.5"
          />
        </label>
        <button
          type="submit"
          disabled={busy || !value.trim()}
          className="rounded bg-ink px-3 py-1.5 text-sm text-paper disabled:opacity-60"
        >
          Add
        </button>
      </form>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      {items.length === 0 ? (
        <p className="text-sm text-muted">Nobody is on the list. Every recipient can be tracked.</p>
      ) : (
        <ul className="divide-y divide-line rounded-lg border border-line">
          {items.map((item) => (
            <li key={item.id} className="flex items-center justify-between gap-3 px-3 py-2">
              <span className="min-w-0">
                <span className="block truncate">{item.value}</span>
                <span className="block text-sm text-muted">
                  {item.kind === "domain" ? "Everyone at this domain" : "This address only"}
                </span>
              </span>
              <button
                type="button"
                disabled={busy}
                onClick={() => run(() => change("DELETE", `/suppressions/${item.id}`))}
                className="rounded border border-line bg-surface px-2 py-1 text-sm text-muted hover:text-ink disabled:opacity-60"
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
