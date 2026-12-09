/**
 * Small multiples: one tile per stock showing the growth of $1 over the period.
 *
 * All tiles share one vertical scale, so a taller line really means more growth. One tile per
 * stock (instead of many coloured lines on one chart) keeps the page to a single data colour.
 */
import { useState } from "react";
import type { Asset } from "../api/types";
import { longDate, percent } from "../lib/format";
import { extent, linearScale } from "../lib/scale";
import { useElementWidth } from "../lib/useElementWidth";
import styles from "./GrowthTiles.module.css";
import { ReturnValue } from "../components/ReturnValue";

interface GrowthTilesProps {
  dates: string[];
  series: Record<string, number[]>;
  assets: Asset[];
}

export function GrowthTiles({ dates, series, assets }: GrowthTilesProps) {
  const all = Object.values(series).flat();
  const [lo, hi] = extent([...all, 1]);
  return (
    <ul className={styles.grid}>
      {assets.map((asset) => (
        <li key={asset.ticker} className={styles.tile}>
          <Tile
            ticker={asset.ticker}
            dates={dates}
            values={series[asset.ticker]}
            domain={[lo, hi]}
            asset={asset}
          />
        </li>
      ))}
    </ul>
  );
}

interface TileProps {
  ticker: string;
  dates: string[];
  values: number[];
  domain: [number, number];
  asset: Asset;
}

const HEIGHT = 84;
const PAD = 6;

function Tile({ ticker, dates, values, domain, asset }: TileProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>(240);
  const [hover, setHover] = useState<number | null>(null);
  const x = linearScale([0, values.length - 1], [PAD, width - PAD]);
  const y = linearScale(domain, [HEIGHT - PAD, PAD]);
  const path = values
    .map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)
    .join("");
  const last = values[values.length - 1];
  const shown = hover ?? values.length - 1;

  const onMove = (clientX: number, rect: DOMRect) => {
    const fraction = (clientX - rect.left - PAD) / Math.max(1, width - 2 * PAD);
    setHover(Math.min(values.length - 1, Math.max(0, Math.round(fraction * (values.length - 1)))));
  };

  return (
    <>
      <div className={styles.header}>
        <span className={styles.ticker}>{ticker}</span>
        <span className={`${styles.reading} tabular`}>
          ${values[shown].toFixed(2)}
          <span className={styles.readingDate}>
            {hover === null ? "at the end" : longDate(dates[hover])}
          </span>
        </span>
      </div>
      <div ref={ref} className={styles.plot}>
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={`${ticker}: $1 grew to $${last.toFixed(2)}`}
          onPointerMove={(event) =>
            onMove(event.clientX, event.currentTarget.getBoundingClientRect())
          }
          onPointerLeave={() => setHover(null)}
        >
          <line
            x1={PAD}
            x2={width - PAD}
            y1={y(1)}
            y2={y(1)}
            stroke="var(--color-line-strong)"
            strokeWidth={1}
          />
          <path
            d={path}
            fill="none"
            stroke={
              values[values.length - 1] >= 1 ? "var(--color-gain-fill)" : "var(--color-loss-fill)"
            }
            strokeWidth={2}
            strokeLinejoin="round"
          />
          {hover !== null && (
            <line
              x1={x(hover)}
              x2={x(hover)}
              y1={PAD}
              y2={HEIGHT - PAD}
              stroke="var(--color-ink)"
              strokeWidth={1}
            />
          )}
          <rect
            x={x(shown) - 4}
            y={y(values[shown]) - 4}
            width={8}
            height={8}
            fill={values[shown] >= 1 ? "var(--color-gain-fill)" : "var(--color-loss-fill)"}
            stroke="var(--color-surface)"
            strokeWidth={2}
          />
        </svg>
      </div>
      <dl className={`${styles.stats} tabular`}>
        <div>
          <dt>Return</dt>
          <dd>
            <ReturnValue value={asset.expectedReturn} /> a year
          </dd>
        </div>
        <div>
          <dt>Volatility</dt>
          <dd>{percent(asset.volatility)}</dd>
        </div>
      </dl>
    </>
  );
}
