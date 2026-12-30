"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

export type Slice = { name: string; value: number; color: string };

function Details({
  active,
  payload,
  total,
}: {
  active?: boolean;
  payload?: { payload: Slice }[];
  total: number;
}) {
  const slice = payload?.[0]?.payload;
  if (!active || !slice) return null;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-lg">
      <p className="flex items-center gap-2 font-semibold text-ink">
        <span className="h-2 w-2 rounded-full" style={{ background: slice.color }} />
        {slice.name}
      </p>
      <p className="mt-1 tabular-nums text-muted">
        {slice.value} of {total} · {Math.round((slice.value / total) * 100)}%
      </p>
    </div>
  );
}

/** The split of sent emails across the four states. The legend beside it carries the numbers. */
export function StateDonut({ slices, total }: { slices: Slice[]; total: number }) {
  const shown = slices.filter((slice) => slice.value > 0);
  return (
    <div className="relative h-44 w-44 shrink-0" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={shown}
            dataKey="value"
            nameKey="name"
            innerRadius={56}
            outerRadius={80}
            paddingAngle={shown.length > 1 ? 2 : 0}
            cornerRadius={4}
            startAngle={90}
            endAngle={-270}
            stroke="none"
            isAnimationActive={false}
          >
            {shown.map((slice) => (
              <Cell key={slice.name} fill={slice.color} />
            ))}
          </Pie>
          <Tooltip content={<Details total={total} />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
        <span className="text-3xl font-semibold tabular-nums leading-none">{total}</span>
        <span className="mt-1 text-xs text-muted">{total === 1 ? "email" : "emails"}</span>
      </div>
    </div>
  );
}
