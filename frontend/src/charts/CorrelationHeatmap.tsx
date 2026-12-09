/**
 * The correlation matrix as a grid of cells.
 *
 * Diverging colour: grey at 0 (unrelated), deeper blue towards +1 (move together), deeper red
 * towards −1 (move apart). Colours are mixed in the OKLab space so equal steps in correlation
 * look like equal steps in colour.
 */
import { useState } from "react";
import { decimal } from "../lib/format";
import { useElementWidth } from "../lib/useElementWidth";
import styles from "./Chart.module.css";
import { ChartTooltip } from "./ChartTooltip";
import heat from "./CorrelationHeatmap.module.css";

// Theme colours (CSS variables), so the heatmap follows the light or dark theme.
const POSITIVE_POLE = "var(--color-heat-positive)";
const NEGATIVE_POLE = "var(--color-negative)";
const NEUTRAL = "var(--color-neutral)";
const LABEL_COLUMN = 64;
const HEADER_ROW = 34;

/** Fill colour for a correlation between −1 and 1. */
export function correlationColor(value: number): string {
  const share = Math.round(Math.min(1, Math.abs(value)) * 100);
  const pole = value >= 0 ? POSITIVE_POLE : NEGATIVE_POLE;
  return `color-mix(in oklab, ${pole} ${share}%, ${NEUTRAL})`;
}

interface CorrelationHeatmapProps {
  tickers: string[];
  matrix: number[][];
}

export function CorrelationHeatmap({ tickers, matrix }: CorrelationHeatmapProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [active, setActive] = useState<[number, number] | null>(null);
  const n = tickers.length;
  const cell = Math.max(18, Math.min(60, Math.floor((width - LABEL_COLUMN) / n)));
  const showValues = cell >= 40;
  const size = LABEL_COLUMN + n * cell;

  return (
    <div ref={ref} className={styles.container}>
      <svg
        className={styles.svg}
        width={size}
        height={HEADER_ROW + n * cell}
        role="img"
        aria-label="Correlation matrix of daily returns"
      >
        {tickers.map((ticker, j) => (
          <text
            key={`col-${ticker}`}
            className={styles.category}
            x={LABEL_COLUMN + j * cell + cell / 2}
            y={HEADER_ROW - 10}
            textAnchor="middle"
            fontSize={n > 12 ? 11 : undefined}
          >
            {n > 16 ? ticker.slice(0, 4) : ticker}
          </text>
        ))}
        {tickers.map((rowTicker, i) => (
          <g key={`row-${rowTicker}`}>
            <text
              className={styles.category}
              x={0}
              y={HEADER_ROW + i * cell + cell / 2}
              dominantBaseline="central"
              fontSize={n > 12 ? 11 : undefined}
            >
              {rowTicker}
            </text>
            {tickers.map((colTicker, j) => {
              const value = matrix[i][j];
              const isActive = active?.[0] === i && active?.[1] === j;
              return (
                <g key={`${rowTicker}-${colTicker}`}>
                  <rect
                    x={LABEL_COLUMN + j * cell + 1}
                    y={HEADER_ROW + i * cell + 1}
                    width={cell - 2}
                    height={cell - 2}
                    style={{ fill: correlationColor(value) }}
                    stroke={isActive ? "var(--color-ink)" : "none"}
                    strokeWidth={2}
                  />
                  {showValues && (
                    <text
                      className={heat.cellValue}
                      x={LABEL_COLUMN + j * cell + cell / 2}
                      y={HEADER_ROW + i * cell + cell / 2}
                      textAnchor="middle"
                      dominantBaseline="central"
                      fill={Math.abs(value) > 0.55 ? "var(--color-on-strong)" : "var(--color-ink)"}
                    >
                      {i === j ? "1" : decimal(value)}
                    </text>
                  )}
                  <rect
                    className={styles.hit}
                    x={LABEL_COLUMN + j * cell}
                    y={HEADER_ROW + i * cell}
                    width={cell}
                    height={cell}
                    tabIndex={i <= j ? 0 : -1}
                    aria-label={`${rowTicker} and ${colTicker}: correlation ${decimal(value)}`}
                    onPointerEnter={() => setActive([i, j])}
                    onPointerLeave={() => setActive(null)}
                    onFocus={() => setActive([i, j])}
                    onBlur={() => setActive(null)}
                  />
                </g>
              );
            })}
          </g>
        ))}
      </svg>
      {active && (
        <ChartTooltip
          x={LABEL_COLUMN + active[1] * cell + cell}
          y={HEADER_ROW + active[0] * cell}
          containerWidth={Math.max(width, size)}
          title={`${tickers[active[0]]} and ${tickers[active[1]]}`}
          rows={[
            { value: decimal(matrix[active[0]][active[1]]), label: "correlation of daily returns" },
          ]}
        />
      )}
      <ScaleLegend />
    </div>
  );
}

/** The colour scale from −1 to +1, with its neutral midpoint labelled. */
function ScaleLegend() {
  const stops = [-1, -0.5, 0, 0.5, 1];
  return (
    <div className={heat.scale}>
      <div
        className={heat.ramp}
        style={{
          background: `linear-gradient(to right, ${stops.map((s) => correlationColor(s)).join(", ")})`,
        }}
        aria-hidden="true"
      />
      <div className={`${heat.scaleLabels} tabular`}>
        <span>−1 move apart</span>
        <span>0 unrelated</span>
        <span>+1 move together</span>
      </div>
    </div>
  );
}
