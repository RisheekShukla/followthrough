// Turns the API's one-entry-per-day list into the points a chart draws.

export type Day = { date: string; sent: number; opened: number; clicked: number; replied: number };
export type Point = Day & { label: string };

// The lines of the "over time" chart. Kept here so server and browser code can both use it.
export const TREND_SERIES = [
  { key: "sent", name: "Sent", color: "var(--chart-sent)" },
  { key: "opened", name: "Opened", color: "var(--chart-emerald)" },
  { key: "clicked", name: "Clicked", color: "var(--chart-blue)" },
] as const;

const SHORT = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

export function dayLabel(date: string): string {
  return SHORT.format(new Date(`${date}T00:00:00Z`));
}

/** Longer periods are drawn as weeks, so the chart never has more than about 30 points. */
export function isWeekly(days: number): boolean {
  return days > 31;
}

/**
 * Daily points for short periods; for long ones, 7-day groups counted back from the last
 * day, so the final point always ends today. Every email lands in exactly one point, which
 * keeps the points adding up to the totals shown above the chart.
 */
export function chartPoints(daily: Day[], days: number): Point[] {
  if (!isWeekly(days)) return daily.map((day) => ({ ...day, label: dayLabel(day.date) }));
  const points: Point[] = [];
  for (let end = daily.length; end > 0; end -= 7) {
    const week = daily.slice(Math.max(0, end - 7), end);
    const sum = (key: "sent" | "opened" | "clicked" | "replied") =>
      week.reduce((total, day) => total + day[key], 0);
    points.unshift({
      date: week[0].date,
      label: dayLabel(week[0].date),
      sent: sum("sent"),
      opened: sum("opened"),
      clicked: sum("clicked"),
      replied: sum("replied"),
    });
  }
  return points;
}
