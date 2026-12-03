/**
 * Horizontal bars that grow left or right from zero: the chart for weights, factor exposures
 * and risk contributions. Positive values are blue, negative values red (a short position),
 * and every bar carries its value at the tip.
 */
import { useState } from "react";
import { useElementWidth } from "../lib/useElementWidth";
import { linearScale, niceDomain, niceTicks } from "../lib/scale";
import styles from "./Chart.module.css";
import { ChartTooltip, type TooltipRow } from "./ChartTooltip";

export interface BarDatum {
  label: string;
  value: number;
  /** An optional target drawn as a black tick, e.g. the required factor exposure. */
  target?: number;
}

interface DivergingBarsProps {
  data: BarDatum[];
  /** Formats values for the bar labels, the axis and the tooltip. */
  format: (value: number) => string;
  /** Tooltip lines for one bar, e.g. the weight and its "per $100" reading. */
  describe: (datum: BarDatum) => TooltipRow[];
  /** A fixed domain keeps the axis steady while a slider changes the values. */
  domain?: [number, number];
  ariaLabel: string;
}

const ROW = 36;
const BAR = 20;
const LABEL_WIDTH = 76;
const VALUE_ROOM = 64;
const AXIS = 28;

export function DivergingBars({
  data: raw,
  format,
  describe,
  domain,
  ariaLabel,
}: DivergingBarsProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);

  // Values within floating-point noise of zero (e.g. −6.7e−16 for an exposure that is exactly 0
  // in theory) are drawn as zero: no sliver of colour, and no axis stretched to make room.
  const largest = Math.max(1e-12, ...raw.map((d) => Math.abs(d.value)));
  const data = raw.map((d) => (Math.abs(d.value) < largest * 1e-9 ? { ...d, value: 0 } : d));

  const values = data.flatMap((d) => (d.target === undefined ? [d.value] : [d.value, d.target]));
  const [lo, hi] = domain ?? niceDomain(Math.min(0, ...values), Math.max(0, ...values), 5);
  const x = linearScale(
    [lo, hi],
    [LABEL_WIDTH + VALUE_ROOM, Math.max(LABEL_WIDTH + VALUE_ROOM + 40, width - VALUE_ROOM)],
  );
  const ticks = niceTicks(lo, hi, 5);
  const height = data.length * ROW + AXIS;
  const zero = x(0);

  return (
    <div ref={ref} className={styles.container}>
      <svg className={styles.svg} width={width} height={height} role="img" aria-label={ariaLabel}>
        {ticks.map((tick) => (
          <g key={tick}>
            <line
              className={tick === 0 ? styles.zero : styles.gridline}
              x1={x(tick)}
              x2={x(tick)}
              y1={0}
              y2={data.length * ROW}
            />
            <text
              className={styles.tick}
              x={x(tick)}
              y={data.length * ROW + 18}
              textAnchor="middle"
            >
              {format(tick)}
            </text>
          </g>
        ))}
        {!ticks.includes(0) && (
          <line className={styles.zero} x1={zero} x2={zero} y1={0} y2={data.length * ROW} />
        )}

        {data.map((datum, index) => {
          const top = index * ROW + (ROW - BAR) / 2;
          const end = x(datum.value);
          const negative = datum.value < 0;
          const faded = active !== null && active !== index;
          return (
            <g key={datum.label} opacity={faded ? 0.4 : 1}>
              <text className={styles.category} x={0} y={top + BAR / 2} dominantBaseline="central">
                {datum.label}
              </text>
              {datum.value !== 0 && (
                <rect
                  x={Math.min(zero, end)}
                  y={top}
                  width={Math.max(1, Math.abs(end - zero))}
                  height={BAR}
                  fill={negative ? "var(--color-negative)" : "var(--color-positive)"}
                />
              )}
              {datum.target !== undefined && (
                <line
                  x1={x(datum.target)}
                  x2={x(datum.target)}
                  y1={top - 4}
                  y2={top + BAR + 4}
                  stroke="var(--color-ink)"
                  strokeWidth={3}
                />
              )}
              <text
                className={styles.value}
                x={negative ? end - 6 : end + 6}
                y={top + BAR / 2}
                textAnchor={negative ? "end" : "start"}
                dominantBaseline="central"
              >
                {format(datum.value)}
              </text>
              <rect
                className={styles.hit}
                x={0}
                y={index * ROW}
                width={width}
                height={ROW}
                tabIndex={0}
                aria-label={`${datum.label}: ${format(datum.value)}`}
                onPointerEnter={() => setActive(index)}
                onPointerLeave={() => setActive(null)}
                onFocus={() => setActive(index)}
                onBlur={() => setActive(null)}
              />
            </g>
          );
        })}
      </svg>
      {active !== null && data[active] && (
        <ChartTooltip
          x={x(data[active].value)}
          y={active * ROW + 4}
          containerWidth={width}
          title={data[active].label}
          rows={describe(data[active])}
        />
      )}
    </div>
  );
}
