/**
 * One stock in full: its company name, the growth of the chosen amount on a chart with dates and
 * dollars, and the numbers a small tile has no room for. The amount is the one chosen above the
 * tiles and applies to every stock, so the tiles stay comparable.
 *
 * Keys: → next stock · ← previous stock · Esc close.
 */
import { useId, useRef, useState, type PointerEvent } from "react";
import type { Asset } from "../api/types";
import { Button } from "../components/Button";
import { ReturnValue } from "../components/ReturnValue";
import { StatRow, StatTile } from "../components/StatTile";
import { companyOf } from "../content/companies";
import { dollars, longDate, multiple, percent, signedPercent } from "../lib/format";
import { extent, linearScale, niceDomain, niceTicks } from "../lib/scale";
import { timeTicks } from "../lib/timeTicks";
import { useElementWidth } from "../lib/useElementWidth";
import { useModal } from "../lib/useModal";
import chart from "./Chart.module.css";
import { ChartTooltip } from "./ChartTooltip";
import styles from "./GrowthDetail.module.css";
import { AmountPicker, money, type Amount } from "./GrowthTiles";

interface GrowthDetailProps {
  assets: Asset[];
  /** The stock shown. */
  ticker: string;
  onTicker: (ticker: string) => void;
  onClose: () => void;
  /** The close before the first return: the day the money is invested. */
  startDate: string;
  /** One date per return, and the growth of $1 on each, per stock. */
  dates: string[];
  series: Record<string, number[]>;
  amount: Amount;
  onAmount: (amount: Amount) => void;
}

export function GrowthDetail(props: GrowthDetailProps) {
  const { assets, ticker, onTicker, onClose, startDate, dates, series, amount, onAmount } = props;
  const dialog = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const index = Math.max(
    0,
    assets.findIndex((a) => a.ticker === ticker),
  );
  const asset = assets[index];
  const previous = assets[(index - 1 + assets.length) % assets.length];
  const next = assets[(index + 1) % assets.length];
  const company = companyOf(ticker);

  useModal(dialog, onClose, (event) => {
    // The amount switch uses the arrow keys itself.
    if (event.target instanceof Element && event.target.closest('[role="radiogroup"]')) return;
    if (event.key === "ArrowRight") onTicker(next.ticker);
    else if (event.key === "ArrowLeft") onTicker(previous.ticker);
  });

  // The line starts at the amount itself, on the day it is invested.
  const allDates = [startDate, ...dates];
  const growth = [1, ...series[ticker]];
  const final = growth[growth.length - 1];
  const endDate = dates[dates.length - 1];

  return (
    <div className={styles.backdrop}>
      <div
        ref={dialog}
        className={styles.window}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        <header className={styles.header}>
          <div className={styles.heading}>
            <p className={styles.eyebrow}>
              Growth of {dollars(amount, false)} · stock {index + 1} of {assets.length}
            </p>
            <h2 id={titleId} className={styles.title}>
              {ticker}
              {company && <span className={styles.company}>{company.name}</span>}
            </h2>
            {company && <p className={styles.sector}>{company.sector}</p>}
          </div>
          <div className={styles.actions}>
            <AmountPicker value={amount} onChange={onAmount} />
            <Button size="sm" icon="cross" onClick={onClose}>
              Close
            </Button>
          </div>
        </header>

        <div className={styles.body}>
          <p className={styles.lead} aria-live="polite">
            <strong>{dollars(amount, false)}</strong> invested in {company?.name ?? ticker} at the
            close on {longDate(startDate)} was worth{" "}
            <strong>{money(final * amount, amount)}</strong> at the close on {longDate(endDate)},
            with dividends reinvested.
          </p>
          <GrowthChart key={ticker} dates={allDates} growth={growth} amount={amount} />
          <StatRow>
            <StatTile
              label="Invested"
              value={dollars(amount, false)}
              caption={`at the close on ${longDate(startDate)}`}
            />
            <StatTile
              label="At the end"
              value={money(final * amount, amount)}
              caption={`on ${longDate(endDate)}`}
            />
            <StatTile label="Multiple" value={multiple(final)} caption="what each dollar became" />
            <StatTile
              label="Return a year"
              value={<ReturnValue value={asset.expectedReturn} />}
              caption="average daily return × 252"
            />
            <StatTile label="Volatility" value={percent(asset.volatility)} caption="per year" />
            <StatTile
              label="Max drawdown"
              value={percent(-asset.maxDrawdown)}
              caption="the largest fall from a peak"
            />
          </StatRow>
          <p className={styles.note}>
            The amount applies to every stock, so the tiles stay comparable.
          </p>
        </div>

        <footer className={styles.footer}>
          <Button size="sm" icon="arrowLeft" onClick={() => onTicker(previous.ticker)}>
            {previous.ticker}
          </Button>
          <p className={styles.keys}>← → other stocks · Esc closes</p>
          <Button size="sm" iconAfter="arrowRight" onClick={() => onTicker(next.ticker)}>
            {next.ticker}
          </Button>
        </footer>
      </div>
    </div>
  );
}

const HEIGHT = 250;
const MARGIN = { top: 14, right: 20, bottom: 32, left: 78 };

interface GrowthChartProps {
  /** The day of investing, then one date per return. */
  dates: string[];
  /** The growth of $1 on each date (1 on the first). */
  growth: number[];
  amount: Amount;
}

/** The value of the amount invested, day by day, with dollars and dates on the axes. */
function GrowthChart({ dates, growth, amount }: GrowthChartProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>(860);
  const [hover, setHover] = useState<number | null>(null);
  const values = growth.map((g) => g * amount);
  const [lo, hi] = extent(values);
  const domain = niceDomain(lo, hi, 5);
  const ticks = niceTicks(domain[0], domain[1], 5);
  const step = ticks.length > 1 ? ticks[1] - ticks[0] : 1;
  const plot = {
    x0: MARGIN.left,
    x1: Math.max(MARGIN.left + 1, width - MARGIN.right),
    y0: MARGIN.top,
    y1: HEIGHT - MARGIN.bottom,
  };
  const x = linearScale([0, values.length - 1], [plot.x0, plot.x1]);
  const y = linearScale(domain, [plot.y1, plot.y0]);
  const path = values
    .map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)
    .join("");
  const colour = (g: number) => (g >= 1 ? "var(--color-gain-fill)" : "var(--color-loss-fill)");
  const last = values.length - 1;
  const shown = hover ?? last;

  const onMove = (event: PointerEvent<SVGRectElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const fraction = (event.clientX - box.left) / Math.max(1, box.width);
    setHover(Math.min(last, Math.max(0, Math.round(fraction * last))));
  };

  return (
    <div ref={ref} className={`${chart.container} ${styles.chart}`}>
      <svg
        className={chart.svg}
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`${dollars(amount, false)} became ${money(values[last], amount)}`}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line className={chart.gridline} x1={plot.x0} x2={plot.x1} y1={y(t)} y2={y(t)} />
            <text className={chart.tick} x={plot.x0 - 10} y={y(t) + 4} textAnchor="end">
              {dollars(t, step < 1)}
            </text>
          </g>
        ))}
        {timeTicks(dates).map((t) => (
          <text
            key={t.index}
            className={chart.tick}
            x={x(t.index)}
            y={plot.y1 + 22}
            textAnchor="middle"
          >
            {t.label}
          </text>
        ))}
        <line
          x1={plot.x0}
          x2={plot.x1}
          y1={y(amount)}
          y2={y(amount)}
          stroke="var(--color-ink-secondary)"
          strokeWidth={1}
          strokeDasharray="4 4"
        />
        <path
          d={path}
          fill="none"
          stroke={colour(growth[last])}
          strokeWidth={2}
          strokeLinejoin="round"
        />
        {hover !== null && (
          <line
            x1={x(hover)}
            x2={x(hover)}
            y1={plot.y0}
            y2={plot.y1}
            stroke="var(--color-ink)"
            strokeWidth={1}
          />
        )}
        <rect
          x={x(shown) - 5}
          y={y(values[shown]) - 5}
          width={10}
          height={10}
          fill={colour(growth[shown])}
          stroke="var(--color-surface)"
          strokeWidth={2}
        />
        <rect
          x={plot.x0}
          y={plot.y0}
          width={plot.x1 - plot.x0}
          height={plot.y1 - plot.y0}
          fill="transparent"
          className={styles.hit}
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}
        />
      </svg>
      {hover !== null && (
        <ChartTooltip
          x={x(hover)}
          y={y(values[hover])}
          containerWidth={width}
          title={longDate(dates[hover])}
          rows={[
            { value: money(values[hover], amount), label: "value at the close" },
            { value: signedPercent(growth[hover] - 1), label: "since the start" },
          ]}
        />
      )}
    </div>
  );
}
