/**
 * Axis labels for a daily time series: the first trading day of each new year, or of each
 * quarter when the series crosses fewer than two year boundaries.
 */
import { monthYear } from "./format";

export interface TimeTick {
  /** Position of the labelled date in the series. */
  index: number;
  label: string;
}

export function timeTicks(dates: string[]): TimeTick[] {
  const years: TimeTick[] = [];
  for (let i = 1; i < dates.length; i++) {
    if (dates[i].slice(0, 4) !== dates[i - 1].slice(0, 4)) {
      years.push({ index: i, label: dates[i].slice(0, 4) });
    }
  }
  if (years.length >= 2) return years;

  const quarters: TimeTick[] = [];
  for (let i = 1; i < dates.length; i++) {
    const month = Number(dates[i].slice(5, 7));
    if (month !== Number(dates[i - 1].slice(5, 7)) && (month - 1) % 3 === 0) {
      quarters.push({ index: i, label: monthYear(dates[i]) });
    }
  }
  return quarters;
}
