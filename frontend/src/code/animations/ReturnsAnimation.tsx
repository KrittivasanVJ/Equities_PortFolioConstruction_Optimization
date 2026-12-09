/**
 * From adjusted close prices to daily returns, on the first days of the sample:
 *   0 the prices  ·  1 one day's return  ·  2 every day  ·  3 every stock, aligned  ·  4 log returns.
 */
import { decimal, longDate, signedPercent } from "../../lib/format";
import { DrawnLine, Plot } from "../plot";
import { Bars, Columns, Equation, Label, Matrix, Readout, Scene } from "../stage";
import styles from "../stage.module.css";
import type { AnimationProps } from "./types";

const MAX_COLUMNS = 8;
const dollars = (value: number) => `$${decimal(value, 2)}`;
const shortDate = (iso: string) => longDate(iso).replace(/ \d{4}$/, "");

export function ReturnsAnimation({ result, phase }: AnimationProps) {
  const { preview } = result.sample;
  const ticker = result.sample.tickers[0];
  const prices = preview.prices[ticker];
  const returns = preview.returns[ticker];
  const days = preview.dates.map(shortDate);

  if (phase <= 1) {
    const [before, after] = [prices[0], prices[1]];
    return (
      <Scene>
        <Equation>
          {phase === 0 ? (
            <>
              {ticker}: adjusted close on the first {prices.length} trading days
            </>
          ) : (
            <>
              r<sub>t</sub> = P<sub>t</sub> / P<sub>t−1</sub> − 1
            </>
          )}
        </Equation>
        <PriceLine prices={prices} days={days} focus={phase === 1} />
        {phase === 1 && (
          <Readout
            name={`${days[1]}: ${dollars(after)} / ${dollars(before)} − 1`}
            value={signedPercent(returns[0], 2)}
          />
        )}
      </Scene>
    );
  }

  if (phase === 2) {
    return (
      <Scene>
        <Equation>{ticker}: one return per day</Equation>
        <Bars
          rows={returns.map((r, t) => ({ label: days[t + 1], value: r }))}
          format={(v) => signedPercent(v, 2)}
          palette="returns"
          stagger={110}
        />
      </Scene>
    );
  }

  if (phase === 3) {
    const tickers = result.sample.tickers.slice(0, MAX_COLUMNS);
    return (
      <Scene>
        <Equation>Every stock, on the same days</Equation>
        <Label>Daily returns in %: a day is kept only if every stock has one</Label>
        <Matrix
          rowLabels={days.slice(1)}
          colLabels={tickers}
          values={returns.map((_, t) => tickers.map((tk) => preview.returns[tk][t] * 100))}
          format={(v) => decimal(v, 2)}
          palette="returns"
          stagger={10}
        />
      </Scene>
    );
  }

  const logs = preview.logReturns[ticker];
  const rows = (values: number[]) => values.map((v, t) => ({ label: days[t + 1], value: v }));
  const domain = Math.max(...returns.map(Math.abs), ...logs.map(Math.abs));
  return (
    <Scene>
      <Equation>R = ln(1 + r): the log return, for the factor regressions</Equation>
      <Columns>
        <div>
          <Label>Simple r (for μ and Σ)</Label>
          <Bars
            rows={rows(returns)}
            format={(v) => signedPercent(v, 2)}
            domain={domain}
            palette="returns"
          />
        </div>
        <div>
          <Label>Log R = ln(1 + r) (for B)</Label>
          <Bars
            rows={rows(logs)}
            format={(v) => signedPercent(v, 2)}
            domain={domain}
            palette="returns"
            stagger={60}
          />
        </div>
      </Columns>
    </Scene>
  );
}

/** The price line; with `focus`, the first two days are marked. */
function PriceLine({ prices, days, focus }: { prices: number[]; days: string[]; focus: boolean }) {
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  const pad = (high - low) * 0.15 || 1;
  return (
    <Plot
      label="Adjusted close prices on the first trading days"
      x={[0, prices.length - 1]}
      y={[low - pad, high + pad]}
      xLabel="Trading day"
      yLabel="Adjusted close"
      xFormat={(i) => days[Math.round(i)] ?? ""}
      yFormat={(v) => `$${decimal(v, 0)}`}
    >
      {(sx, sy) => (
        <>
          <DrawnLine points={prices.map((p, i) => [sx(i), sy(p)])} accent={false} />
          {prices.map((p, i) => (
            <circle
              key={i}
              className={focus && i < 2 ? styles.markerAccent : styles.marker}
              r={focus && i < 2 ? 8 : 5}
              cx={sx(i)}
              cy={sy(p)}
            />
          ))}
          {focus && (
            <text className={styles.markerLabel} x={sx(1) + 12} y={sy(prices[1]) - 10}>
              P<tspan dy="4">t</tspan>
              <tspan dy="-4"> = {dollars(prices[1])}</tspan>
            </text>
          )}
        </>
      )}
    </Plot>
  );
}
