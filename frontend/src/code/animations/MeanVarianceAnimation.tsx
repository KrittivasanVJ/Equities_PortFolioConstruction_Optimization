/**
 * The Mean-Variance portfolio, w(λ) = w_GMVP + z/λ, for the λ chosen in step 5:
 *   0 the two solves  ·  1 A and C  ·  2 the GMVP and the tilt z  ·  3 sweep λ  ·  4 the frontier.
 *
 * The sweep steps through the server's own portfolios (one per λ), from the most cautious λ
 * down to the chosen one, so every weight shown is a weight the server computed.
 */
import type { Analysis } from "../../api/types";
import { One, SigmaInv, T } from "../../components/Formula";
import {
  decimal,
  integer,
  percent,
  riskAversion,
  signedDecimal,
  signedPercent,
} from "../../lib/format";
import { ReturnValue } from "../../components/ReturnValue";
import { DrawnLine, Plot } from "../plot";
import { Bars, Columns, Equation, Label, Readout, Scene, useStepper } from "../stage";
import styles from "../stage.module.css";
import { firstRows, type AnimationProps } from "./types";

const SWEEP_MS = 3600;
const signedInteger = (value: number) => (value < 0 ? "−" : "") + integer(Math.abs(value));

export function MeanVarianceAnimation({ result, selection, phase }: AnimationProps) {
  const tickers = result.sample.tickers;
  const { A, C, tilt } = result.meanVariance;
  const x = result.gmvp.rawWeights; // Σ⁻¹1
  const y = tilt.map((z, i) => z + (A / C) * x[i]); // Σ⁻¹μ, since z = y − (A/C)x
  const rows = (values: number[]) =>
    firstRows(tickers).map((ticker, i) => ({ label: ticker, value: values[i] }));

  if (phase === 0) {
    return (
      <Scene>
        <Equation>
          x = <SigmaInv />
          <One /> &nbsp; and &nbsp; y = <SigmaInv />μ
        </Equation>
        <Columns>
          <div>
            <Label>x = Σ⁻¹1</Label>
            <Bars rows={rows(x)} format={signedInteger} stagger={50} />
          </div>
          <div>
            <Label>y = Σ⁻¹μ</Label>
            <Bars rows={rows(y)} format={(v) => signedDecimal(v, 2)} stagger={50} />
          </div>
        </Columns>
      </Scene>
    );
  }

  if (phase === 1) {
    return (
      <Scene>
        <Readout
          name={
            <>
              A ={" "}
              <T>
                <One />
              </T>
              <SigmaInv />μ
            </>
          }
          value={decimal(A, 3)}
        />
        <Readout
          name={
            <>
              C ={" "}
              <T>
                <One />
              </T>
              <SigmaInv />
              <One />
            </>
          }
          value={integer(C)}
        />
        <Equation muted>
          The budget multiplier for any λ: γ = (A − λ) / C, so that the weights always sum to 1.
        </Equation>
      </Scene>
    );
  }

  if (phase === 2) {
    return (
      <Scene>
        <Equation>
          w<sub>GMVP</sub> = x / C &nbsp;·&nbsp; z = y − (A / C) x
        </Equation>
        <Columns>
          <div>
            <Label>The GMVP (sums to 1)</Label>
            <Bars rows={rows(result.gmvp.weights)} format={signedPercent} stagger={50} />
          </div>
          <div>
            <Label>The tilt z (sums to 0)</Label>
            <Bars rows={rows(tilt)} format={(v) => signedDecimal(v, 2)} stagger={50} />
          </div>
        </Columns>
      </Scene>
    );
  }

  // A new key restarts the sweep when the frontier appears.
  return (
    <Sweep key={phase} result={result} chosen={selection.lambdaIndex} showFrontier={phase === 4} />
  );
}

/** λ moves from the most cautious value down to the chosen one: bars, or the frontier point. */
function Sweep({
  result,
  chosen,
  showFrontier,
}: {
  result: Analysis;
  chosen: number;
  showFrontier: boolean;
}) {
  const points = result.meanVariance.points; // ordered from small λ to large λ
  const path = points.map((_, i) => points.length - 1 - i).filter((i) => i >= chosen);
  const step = useStepper(path.length, SWEEP_MS / path.length);
  const index = path[step];
  const point = points[index];
  const tickers = result.sample.tickers;
  const domain = Math.max(
    ...points[chosen].weights.map(Math.abs),
    ...result.gmvp.weights.map(Math.abs),
  );

  return (
    <Scene>
      <Equation>
        w(λ) = w<sub>GMVP</sub> + z / λ &nbsp;·&nbsp; λ ={" "}
        <span className="tabular">{riskAversion(point.riskAversion)}</span>
      </Equation>
      {showFrontier ? (
        <Frontier result={result} index={index} chosen={chosen} />
      ) : (
        <Bars
          rows={firstRows(tickers).map((ticker, i) => ({ label: ticker, value: point.weights[i] }))}
          format={signedPercent}
          domain={domain}
        />
      )}
      <Readout
        name="Expected return · volatility per year"
        value={
          <>
            <ReturnValue value={point.metrics.expectedReturn} /> ·{" "}
            {percent(point.metrics.volatility)}
          </>
        }
      />
    </Scene>
  );
}

/** The frontier around the chosen portfolio (very small λ would push it far off the chart). */
function Frontier({ result, index, chosen }: { result: Analysis; index: number; chosen: number }) {
  const points = result.meanVariance.points;
  const limit = Math.max(
    2.2 * points[chosen].metrics.volatility,
    2.5 * result.gmvp.metrics.volatility,
  );
  const coordinates = points
    .map((p) => [p.metrics.volatility, p.metrics.expectedReturn] as const)
    .filter(([v]) => v <= limit);
  const returns = coordinates.map(([, r]) => r);
  const current = points[index].metrics;
  return (
    <Plot
      label="Efficient frontier: expected return against volatility, one point per λ"
      x={[0, limit]}
      y={[Math.min(0, ...returns), Math.max(...returns)]}
      xLabel="Volatility per year"
      yLabel="Expected return per year"
      xFormat={(v) => percent(v, 0)}
      yFormat={(v) => percent(v, 0)}
    >
      {(sx, sy) => (
        <>
          <DrawnLine points={coordinates.map(([v, r]) => [sx(v), sy(r)])} />
          <circle
            className={styles.marker}
            r={6}
            cx={sx(result.gmvp.metrics.volatility)}
            cy={sy(result.gmvp.metrics.expectedReturn)}
          />
          <text
            className={styles.markerLabel}
            x={sx(result.gmvp.metrics.volatility) + 10}
            y={sy(result.gmvp.metrics.expectedReturn) + 4}
          >
            GMVP
          </text>
          <circle
            className={styles.markerAccent}
            r={8}
            cx={sx(current.volatility)}
            cy={sy(current.expectedReturn)}
          />
          {index === chosen && (
            <text
              className={styles.markerLabel}
              x={sx(current.volatility) + 12}
              y={sy(current.expectedReturn) - 8}
            >
              Your λ = {riskAversion(points[chosen].riskAversion)}
            </text>
          )}
        </>
      )}
    </Plot>
  );
}
