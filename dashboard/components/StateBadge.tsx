import { STATE_INFO, type State } from "@/lib/labels";

// Each state has its own colour and its own words, so colour is never the only cue.
export const STATE_STYLE: Record<State, { badge: string }> = {
  full_signal: { badge: "bg-ok-soft text-ok ring-ok-line" },
  engaged_without_open: { badge: "bg-info-soft text-info ring-info-line" },
  open_only: { badge: "bg-warn-soft text-warn ring-warn-line" },
  no_signal: { badge: "bg-paper text-muted ring-line" },
};

// The same four states as chart colours (checked for colour-blind separation in both themes).
export const STATE_COLOR: Record<State, string> = {
  full_signal: "var(--chart-emerald)",
  engaged_without_open: "var(--chart-blue)",
  open_only: "var(--chart-amber)",
  no_signal: "var(--chart-sent)",
};

export function StateBadge({ state }: { state: State }) {
  return (
    <span
      title={STATE_INFO[state].meaning}
      className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${STATE_STYLE[state].badge}`}
    >
      {STATE_INFO[state].label}
    </span>
  );
}
