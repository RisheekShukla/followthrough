import { describe, expect, it } from "vitest";

import { chartPoints, dayLabel, type Day } from "../lib/series";

function days(count: number): Day[] {
  return Array.from({ length: count }, (_, i) => ({
    date: new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10),
    sent: i + 1,
    opened: i % 2,
    clicked: i % 3 === 0 ? 1 : 0,
    replied: 0,
  }));
}
const total = (points: { sent: number }[]) => points.reduce((sum, p) => sum + p.sent, 0);

describe("chartPoints", () => {
  it("keeps one point per day for short periods", () => {
    const points = chartPoints(days(8), 7);
    expect(points).toHaveLength(8);
    expect(points[0].label).toBe("Jan 1");
  });

  it("groups long periods into weeks that end on the last day", () => {
    const daily = days(91);
    const points = chartPoints(daily, 90);
    expect(points).toHaveLength(13);
    expect(points.at(-1)?.date).toBe(daily[84].date);
    expect(points.at(-1)?.sent).toBe(85 + 86 + 87 + 88 + 89 + 90 + 91);
  });

  it("never loses or double-counts an email when grouping", () => {
    for (const length of [32, 60, 91, 93]) {
      const daily = days(length);
      expect(total(chartPoints(daily, 90))).toBe(total(daily));
    }
  });

  it("labels days the same way in every time zone", () => {
    expect(dayLabel("2026-12-29")).toBe("Dec 29");
  });
});
