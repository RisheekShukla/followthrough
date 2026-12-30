"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { TREND_SERIES, type Point } from "@/lib/series";

function Details({
  active,
  payload,
  weekly,
}: {
  active?: boolean;
  payload?: { payload: Point }[];
  weekly: boolean;
}) {
  const point = payload?.[0]?.payload;
  if (!active || !point) return null;
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold text-ink">
        {weekly ? `Week of ${point.label}` : point.label}
      </p>
      <ul className="mt-1.5 grid gap-1">
        {TREND_SERIES.map((series) => (
          <li key={series.key} className="flex items-center gap-2 text-ink">
            <span className="h-2 w-2 rounded-full" style={{ background: series.color }} />
            <span className="text-muted">{series.name}</span>
            <span className="ml-auto pl-4 font-semibold tabular-nums">{point[series.key]}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Emails sent per day (or week), and how many of those were later opened and clicked. */
export function TrendChart({ points, weekly }: { points: Point[]; weekly: boolean }) {
  const tick = { fill: "var(--app-muted)", fontSize: 12 };
  return (
    <div className="h-[19rem] w-full" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={points}
          margin={{ top: 8, right: 8, bottom: 0, left: 0 }}
          barGap={2}
          barCategoryGap="18%"
        >
          <CartesianGrid vertical={false} stroke="var(--app-line)" />
          {/* Two layers on the same days: "sent" is a wide bar at the back, and the opened
              and clicked bars stand inside it, because they are part of what was sent. */}
          <XAxis
            xAxisId="back"
            dataKey="label"
            tick={tick}
            tickLine={false}
            axisLine={{ stroke: "var(--app-line)" }}
            interval="preserveStartEnd"
            minTickGap={28}
          />
          <XAxis xAxisId="front" dataKey="label" hide />
          <YAxis allowDecimals={false} tick={tick} tickLine={false} axisLine={false} width={28} />
          <Tooltip
            content={<Details weekly={weekly} />}
            cursor={{ fill: "var(--app-paper)" }}
          />
          {TREND_SERIES.map((series) => (
            <Bar
              key={series.key}
              xAxisId={series.key === "sent" ? "back" : "front"}
              dataKey={series.key}
              name={series.name}
              fill={series.color}
              fillOpacity={series.key === "sent" ? 0.45 : 1}
              radius={[3, 3, 0, 0]}
              maxBarSize={series.key === "sent" ? 34 : 12}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
