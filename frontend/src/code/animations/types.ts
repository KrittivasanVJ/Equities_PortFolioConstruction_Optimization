import type { Selection } from "../../analysis/AnalysisContext";
import type { Analysis } from "../../api/types";

/** What every animation receives: the analysis it explains and the phase to show. */
export interface AnimationProps {
  result: Analysis;
  selection: Selection;
  /** The current phase, an index into the topic's tour (content/codeTours.ts). */
  phase: number;
}

/** At most this many stocks are drawn one by one; larger portfolios show the first ones. */
export const MAX_ROWS = 12;

/** The first `MAX_ROWS` items, for animations that draw one row per stock. */
export function firstRows<T>(items: T[]): T[] {
  return items.slice(0, MAX_ROWS);
}
