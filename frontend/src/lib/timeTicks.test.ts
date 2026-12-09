import { describe, expect, it } from "vitest";
import { timeTicks } from "./timeTicks";

/** Every weekday from `start` to `end` (a stand-in for trading days). */
function weekdays(start: string, end: string): string[] {
  const days: string[] = [];
  for (let d = new Date(`${start}T00:00:00Z`); d <= new Date(`${end}T00:00:00Z`);) {
    if (d.getUTCDay() !== 0 && d.getUTCDay() !== 6) days.push(d.toISOString().slice(0, 10));
    d = new Date(d.getTime() + 86_400_000);
  }
  return days;
}

describe("timeTicks", () => {
  it("labels each new year of a five-year series", () => {
    const dates = weekdays("2021-01-04", "2025-12-31");
    const ticks = timeTicks(dates);
    expect(ticks.map((t) => t.label)).toEqual(["2022", "2023", "2024", "2025"]);
    for (const t of ticks) expect(dates[t.index].slice(5)).toMatch(/^01-0[1-7]$/);
  });

  it("labels quarters when the series is shorter", () => {
    const ticks = timeTicks(weekdays("2024-02-01", "2024-12-31"));
    expect(ticks.map((t) => t.label)).toEqual(["Apr 2024", "Jul 2024", "Oct 2024"]);
  });
});
