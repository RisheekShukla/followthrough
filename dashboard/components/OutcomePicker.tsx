"use client";

import { change } from "@/lib/client";
import { OUTCOME_LABEL, OUTCOMES, type OutcomeType } from "@/lib/labels";

import { useAction } from "./useAction";

export function OutcomePicker({ id, current }: { id: string; current: OutcomeType | null }) {
  const { run, busy, error } = useAction();
  return (
    <div>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Outcome">
        {OUTCOMES.map((outcome) => {
          const active = outcome === current;
          return (
            <button
              key={outcome}
              type="button"
              disabled={busy}
              aria-pressed={active}
              onClick={() =>
                run(() =>
                  change("PATCH", `/messages/${id}/outcome`, { outcome: active ? null : outcome }),
                )
              }
              className={`rounded-full border px-3 py-1 text-sm disabled:opacity-60 ${
                active
                  ? "border-ink bg-ink text-paper"
                  : "border-line bg-surface text-muted hover:text-ink"
              }`}
            >
              {OUTCOME_LABEL[outcome]}
            </button>
          );
        })}
      </div>
      <p className="mt-2 text-sm text-muted">
        {current ? "Click the selected one again to clear it." : "Nothing recorded yet."}
      </p>
      {error && (
        <p role="alert" className="mt-1 text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
