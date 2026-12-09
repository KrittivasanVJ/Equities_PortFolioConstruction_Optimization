/**
 * The factor loadings B (factors × stocks), one least-squares regression per stock:
 *   0 log returns R  ·  1 the five factors  ·  2 fit a line  ·  3 a column of B  ·  4 all of B.
 *
 * The plots use evenly spaced days of the regression sample sent by the server; the line and
 * the coefficients are the server's estimates over all days.
 */
import type { Analysis } from "../../api/types";
import { decimal, monthYear, percent, signedDecimal } from "../../lib/format";
import { DrawnLine, Plot } from "../plot";
import { Bars, Equation, Label, Matrix, Readout, Scene, useEntered } from "../stage";
import styles from "../stage.module.css";
import type { AnimationProps } from "./types";

/** The coefficient letters of the lecture's factor model. */
const SYMBOL: Record<string, string> = { "Mkt-RF": "β", SMB: "s", HML: "h", RMW: "r", CMA: "c" };

export function FactorsAnimation({ result, phase }: AnimationProps) {
  const { regression, names, loadings, rSquared, alpha } = result.factors;
  const ticker = result.sample.tickers[0];
  const market = names[0];
  const stock = regression.logReturns[ticker];
  const model = <>R = α + {names.map((n) => `${SYMBOL[n] ?? "b"}·${n}`).join(" + ")} + ε</>;

  if (phase === 0 || phase === 1) {
    const showFactor = phase === 1;
    return (
      <Scene>
        <Equation>
          {showFactor ? (
            <>X = [ 1, {names.join(", ")} ]</>
          ) : (
            <>R = ln(1 + r) &nbsp;(RF is not subtracted)</>
          )}
        </Equation>
        <Label>
          {showFactor ? `The ${market} factor, daily` : `${ticker}: daily log return`} ·{" "}
          {regression.dates.length} evenly spaced days
        </Label>
        <TimeSeries
          key={phase}
          result={result}
          values={showFactor ? regression.factors[market] : stock}
          accent={showFactor}
        />
      </Scene>
    );
  }

  if (phase === 2) {
    const beta = loadings[0][0];
    return (
      <Scene>
        <Equation>{model}</Equation>
        <Scatter
          x={regression.factors[market]}
          y={stock}
          alpha={alpha[0] / 252}
          beta={beta}
          xLabel={`${market} (daily)`}
          yLabel={`${ticker} log return (daily)`}
        />
        <Readout
          name={`${ticker}: market loading β · R²`}
          value={`${signedDecimal(beta, 2)} · ${decimal(rSquared[0], 2)}`}
        />
      </Scene>
    );
  }

  if (phase === 3) {
    return (
      <Scene>
        <Equation>{model}</Equation>
        <Label>{ticker}'s column of B: its loading on each factor</Label>
        <Bars
          rows={names.map((n, k) => ({ label: n, value: loadings[k][0] }))}
          format={(v) => signedDecimal(v, 2)}
          stagger={150}
        />
      </Scene>
    );
  }

  return (
    <Scene>
      <Equation>
        B: {names.length} factors × {result.sample.tickers.length} stocks
      </Equation>
      <Matrix
        rowLabels={names}
        colLabels={result.sample.tickers}
        values={loadings}
        format={(v) => signedDecimal(v, 2)}
        highlight={(_, column) => column === 0}
        stagger={25}
      />
    </Scene>
  );
}

function TimeSeries({
  result,
  values,
  accent,
}: {
  result: Analysis;
  values: number[];
  accent: boolean;
}) {
  const dates = result.factors.regression.dates;
  const largest = Math.max(...values.map(Math.abs));
  return (
    <Plot
      label="Daily values over the regression window"
      x={[0, values.length - 1]}
      y={[-largest, largest]}
      xLabel="Date"
      yLabel="Daily, %"
      xFormat={(i) => monthYear(dates[Math.min(dates.length - 1, Math.max(0, Math.round(i)))])}
      yFormat={(v) => percent(v, 0)}
    >
      {(sx, sy) => <DrawnLine points={values.map((v, i) => [sx(i), sy(v)])} accent={accent} />}
    </Plot>
  );
}

interface ScatterProps {
  x: number[];
  y: number[];
  alpha: number;
  beta: number;
  xLabel: string;
  yLabel: string;
}

/** The days as dots, then the fitted line y = α + βx drawing itself across. */
function Scatter({ x, y, alpha, beta, xLabel, yLabel }: ScatterProps) {
  const entered = useEntered();
  const xMax = Math.max(...x.map(Math.abs));
  const yMax = Math.max(...y.map(Math.abs));
  return (
    <Plot
      label="Scatter of the stock's log return against the market factor, with the fitted line"
      x={[-xMax, xMax]}
      y={[-yMax, yMax]}
      xLabel={xLabel}
      yLabel={yLabel}
      xFormat={(v) => percent(v, 0)}
      yFormat={(v) => percent(v, 0)}
    >
      {(sx, sy) => (
        <>
          {x.map((xi, i) => (
            <circle
              key={i}
              className={styles.point}
              r={3.5}
              cx={sx(xi)}
              cy={sy(y[i])}
              style={{ opacity: entered ? undefined : 0, transitionDelay: `${i * 6}ms` }}
            />
          ))}
          <DrawnLine
            points={[
              [sx(-xMax), sy(alpha - beta * xMax)],
              [sx(xMax), sy(alpha + beta * xMax)],
            ]}
          />
        </>
      )}
    </Plot>
  );
}
