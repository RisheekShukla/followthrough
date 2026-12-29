import { STATE_INFO, type State } from "@/lib/labels";

// Each state has its own colour and its own words, so colour is never the only cue.
export const STATE_STYLE: Record<State, { badge: string; bar: string }> = {
  full_signal: { badge: "bg-emerald-50 text-emerald-800 ring-emerald-200", bar: "bg-emerald-500" },
  engaged_without_open: { badge: "bg-sky-50 text-sky-800 ring-sky-200", bar: "bg-sky-500" },
  open_only: { badge: "bg-amber-50 text-amber-900 ring-amber-200", bar: "bg-amber-400" },
  no_signal: { badge: "bg-slate-100 text-slate-700 ring-slate-200", bar: "bg-slate-300" },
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
