/**
 * Small multiples: one tile per stock showing the growth of an amount invested at the start
 * ($1 unless another amount is chosen) over the period.
 *
 * All tiles share one vertical scale, so a taller line really means more growth. One tile per
 * stock (instead of many coloured lines on one chart) keeps the page to a single data colour.
 * Selecting a tile opens it in full (GrowthDetail).
 */
import { useState, type KeyboardEvent } from "react";
import type { Asset } from "../api/types";
import { SegmentedControl } from "../components/SegmentedControl";
import { dollars, longDate, percent } from "../lib/format";
import { extent, linearScale } from "../lib/scale";
import { useElementWidth } from "../lib/useElementWidth";
import styles from "./GrowthTiles.module.css";
import { ReturnValue } from "../components/ReturnValue";

/** The amounts that can be invested; the growth is the same, only the dollars scale. */
export const AMOUNTS = [1, 100, 1000, 10000] as const;
export type Amount = (typeof AMOUNTS)[number];

/** Dollars at the precision an amount calls for: cents for $1, whole dollars from $100. */
export function money(value: number, amount: Amount): string {
  return dollars(value, amount < 100);
}

export function AmountPicker({
  value,
  onChange,
}: {
  value: Amount;
  onChange: (a: Amount) => void;
}) {
  return (
    <div className={styles.amount}>
      <span className={styles.amountLabel} aria-hidden="true">
        Amount invested
      </span>
      <SegmentedControl<Amount>
        label="Amount invested"
        size="sm"
        value={value}
        onChange={onChange}
        options={AMOUNTS.map((a) => ({ value: a, label: dollars(a, false) }))}
      />
    </div>
  );
}

interface GrowthTilesProps {
  dates: string[];
  series: Record<string, number[]>;
  assets: Asset[];
  amount: Amount;
  /** A tile was selected: show that stock in full. */
  onOpen: (ticker: string) => void;
}

export function GrowthTiles({ dates, series, assets, amount, onOpen }: GrowthTilesProps) {
  const all = Object.values(series).flat();
  const [lo, hi] = extent([...all, 1]);
  return (
    <ul className={styles.grid}>
      {assets.map((asset) => (
        <li key={asset.ticker}>
          <Tile
            ticker={asset.ticker}
            dates={dates}
            values={series[asset.ticker]}
            domain={[lo, hi]}
            asset={asset}
            amount={amount}
            onOpen={() => onOpen(asset.ticker)}
          />
        </li>
      ))}
    </ul>
  );
}

interface TileProps {
  ticker: string;
  dates: string[];
  /** Growth of $1: the value of $1 invested at the start, on each date. */
  values: number[];
  domain: [number, number];
  asset: Asset;
  amount: Amount;
  onOpen: () => void;
}

const HEIGHT = 84;
const PAD = 6;

function Tile({ ticker, dates, values, domain, asset, amount, onOpen }: TileProps) {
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
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onOpen();
    }
  };

  return (
    <div
      role="button"
      tabIndex={0}
      className={styles.tile}
      data-ticker={ticker}
      aria-label={
        `${ticker}: ${dollars(amount, false)} became ${money(last * amount, amount)}; ` +
        `return ${percent(asset.expectedReturn)} a year, volatility ${percent(asset.volatility)}. ` +
        "Show it in full."
      }
      onClick={onOpen}
      onKeyDown={onKeyDown}
    >
      <div className={styles.header}>
        <span className={styles.ticker}>{ticker}</span>
        <span className={`${styles.reading} tabular`}>
          {money(values[shown] * amount, amount)}
          <span className={styles.readingDate}>
            {hover === null ? "at the end" : longDate(dates[hover])}
          </span>
        </span>
      </div>
      <div ref={ref} className={styles.plot}>
        <svg
          width={width}
          height={HEIGHT}
          aria-hidden="true"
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
            stroke={last >= 1 ? "var(--color-gain-fill)" : "var(--color-loss-fill)"}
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
    </div>
  );
}
