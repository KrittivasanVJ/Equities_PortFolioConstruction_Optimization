/**
 * The chart readout that follows the pointer (or the focused mark). Values lead and labels
 * follow: the reader already knows which mark they pointed at and wants the number.
 */
import type { ReactNode } from "react";
import styles from "./Chart.module.css";

export interface TooltipRow {
  value: string;
  label: string;
}

interface ChartTooltipProps {
  /** Position of the pointer inside the chart container, in pixels. */
  x: number;
  y: number;
  containerWidth: number;
  title: ReactNode;
  rows: TooltipRow[];
}

const WIDTH = 230;

export function ChartTooltip({ x, y, containerWidth, title, rows }: ChartTooltipProps) {
  const flip = x + 16 + WIDTH > containerWidth;
  const left = flip ? Math.max(0, x - 16 - WIDTH) : x + 16;
  return (
    <div
      className={styles.tooltip}
      style={{ left, top: Math.max(0, y - 8), width: WIDTH }}
      aria-hidden="true"
    >
      <p className={styles.tooltipTitle}>{title}</p>
      {rows.map((row) => (
        <p key={row.label} className={styles.tooltipRow}>
          <span className={`${styles.tooltipValue} tabular`}>{row.value}</span>
          <span className={styles.tooltipLabel}>{row.label}</span>
        </p>
      ))}
    </div>
  );
}
