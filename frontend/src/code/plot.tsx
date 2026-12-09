/**
 * A small SVG plot with axes for the animations (the frontier, a price line, a scatter).
 * Children receive the two scales and draw in pixel coordinates.
 */
import type { CSSProperties, ReactNode } from "react";
import { linearScale, niceDomain, niceTicks, type LinearScale } from "../lib/scale";
import { useEntered } from "./stage";
import styles from "./stage.module.css";

const SIZE = { width: 560, height: 280, left: 64, right: 16, top: 14, bottom: 44 };

interface PlotProps {
  /** What the plot shows, for screen readers. */
  label: string;
  x: [number, number];
  y: [number, number];
  xLabel: string;
  yLabel: string;
  xFormat: (value: number) => string;
  yFormat: (value: number) => string;
  children: (x: LinearScale, y: LinearScale) => ReactNode;
}

export function Plot({ label, x, y, xLabel, yLabel, xFormat, yFormat, children }: PlotProps) {
  const sx = linearScale(niceDomain(...x), [SIZE.left, SIZE.width - SIZE.right]);
  const sy = linearScale(niceDomain(...y), [SIZE.height - SIZE.bottom, SIZE.top]);
  const bottom = SIZE.height - SIZE.bottom;
  return (
    <svg
      className={styles.plot}
      viewBox={`0 0 ${SIZE.width} ${SIZE.height}`}
      role="img"
      aria-label={label}
    >
      {niceTicks(...sy.domain).map((t) => (
        <g key={`y${t}`}>
          <line
            className={styles.grid}
            x1={SIZE.left}
            x2={SIZE.width - SIZE.right}
            y1={sy(t)}
            y2={sy(t)}
          />
          <text className={styles.tick} x={SIZE.left - 8} y={sy(t) + 4} textAnchor="end">
            {yFormat(t)}
          </text>
        </g>
      ))}
      {niceTicks(...sx.domain).map((t) => (
        <text key={`x${t}`} className={styles.tick} x={sx(t)} y={bottom + 18} textAnchor="middle">
          {xFormat(t)}
        </text>
      ))}
      <line
        className={styles.axis}
        x1={SIZE.left}
        x2={SIZE.width - SIZE.right}
        y1={bottom}
        y2={bottom}
      />
      <text
        className={styles.axisLabel}
        x={(SIZE.left + SIZE.width - SIZE.right) / 2}
        y={SIZE.height - 4}
        textAnchor="middle"
      >
        {xLabel}
      </text>
      <text
        className={styles.axisLabel}
        transform={`translate(14 ${(SIZE.top + bottom) / 2}) rotate(-90)`}
        textAnchor="middle"
      >
        {yLabel}
      </text>
      {children(sx, sy)}
    </svg>
  );
}

/** A line through `points` that draws itself from left to right when it first appears. */
export function DrawnLine({
  points,
  accent = true,
}: {
  points: [number, number][];
  accent?: boolean;
}) {
  const entered = useEntered();
  const style: CSSProperties = { strokeDasharray: 1, strokeDashoffset: entered ? 0 : 1 };
  return (
    <path
      className={accent ? styles.lineAccent : styles.line}
      d={points.map(([px, py], i) => `${i ? "L" : "M"}${px.toFixed(1)},${py.toFixed(1)}`).join("")}
      pathLength={1}
      style={style}
    />
  );
}
