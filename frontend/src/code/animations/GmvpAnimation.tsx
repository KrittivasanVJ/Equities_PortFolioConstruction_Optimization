/**
 * The GMVP, w = Σ⁻¹1 / 1ᵀΣ⁻¹1, with the user's numbers:
 *   0 Σ  ·  1 solve Σx = 1  ·  2 add up x  ·  3 divide by the sum  ·  4 why it is the minimum.
 */
import { One, SigmaInv, T } from "../../components/Formula";
import { decimal, integer, percent, signedPercent } from "../../lib/format";
import {
  Bars,
  Columns,
  Equation,
  Label,
  Matrix,
  Passed,
  Readout,
  Scene,
  useCountUp,
} from "../stage";
import { firstRows, MAX_ROWS, type AnimationProps } from "./types";

const signedInteger = (value: number) => (value < 0 ? "−" : "") + integer(Math.abs(value));

export function GmvpAnimation({ result, phase }: AnimationProps) {
  const tickers = result.sample.tickers;
  const { rawWeights, total, weights, riskContributions, checks, metrics } = result.gmvp;

  if (phase === 0) {
    return (
      <Scene>
        <Equation>
          minimise&nbsp; <T>w</T>Σw &nbsp; subject to &nbsp; <T>w</T>
          <One /> = 1
        </Equation>
        <Label>Σ, the daily covariance matrix (× 10⁻⁴)</Label>
        <Matrix
          rowLabels={tickers}
          colLabels={tickers}
          values={result.estimates.covarianceDaily.map((row) => row.map((v) => v * 1e4))}
          format={(v) => decimal(v, 1)}
          showValues={tickers.length <= 8}
          stagger={12}
        />
      </Scene>
    );
  }

  if (phase === 4) {
    const marginal = checks.find((c) => c.label.includes("marginal risk"));
    return (
      <Scene>
        <PairedBars tickers={tickers} weights={weights} contributions={riskContributions} />
        {marginal?.passed && (
          <Passed>Every stock adds the same marginal risk ({marginal.detail})</Passed>
        )}
        <Readout
          name="Volatility per year"
          value={`${percent(metrics.volatility)} vs ${percent(result.equalWeight.metrics.volatility)} for equal weight`}
        />
      </Scene>
    );
  }

  // Phases 1–3 share one set of bars, so the change from x to w is a smooth relabelling.
  const showWeights = phase === 3;
  const rows = firstRows(tickers).map((ticker, i) => ({
    label: ticker,
    value: showWeights ? weights[i] : rawWeights[i],
  }));
  return (
    <Scene>
      <Equation>
        {showWeights ? (
          <>
            w = x ÷{" "}
            <T>
              <One />
            </T>
            <SigmaInv />
            <One />
          </>
        ) : (
          <>
            Σ x = <One /> &nbsp;⟹&nbsp; x = <SigmaInv />
            <One />
          </>
        )}
      </Equation>
      <Label>
        {showWeights ? "w: the GMVP weights" : "x: the raw weights, one per stock"}
        {tickers.length > MAX_ROWS && ` (first ${MAX_ROWS} of ${tickers.length})`}
      </Label>
      <Bars rows={rows} format={showWeights ? signedPercent : signedInteger} stagger={60} />
      {phase === 2 && <SumReadout total={total} />}
      {phase === 3 && (
        <Readout name="Sum of the weights" value={percent(weights.reduce((a, b) => a + b, 0))} />
      )}
    </Scene>
  );
}

function SumReadout({ total }: { total: number }) {
  const shown = useCountUp(total);
  return (
    <Readout
      name={
        <>
          <T>
            <One />
          </T>
          <SigmaInv />
          <One /> = x₁ + x₂ + …
        </>
      }
      value={integer(shown)}
    />
  );
}

/** Weight and share of risk side by side: for the GMVP the two columns match. */
function PairedBars({
  tickers,
  weights,
  contributions,
}: {
  tickers: string[];
  weights: number[];
  contributions: number[];
}) {
  const domain = Math.max(...weights.map(Math.abs), ...contributions.map(Math.abs));
  const rows = (values: number[]) =>
    firstRows(tickers).map((ticker, i) => ({ label: ticker, value: values[i] }));
  return (
    <Columns>
      <div>
        <Label>Weight w</Label>
        <Bars rows={rows(weights)} format={signedPercent} domain={domain} stagger={40} />
      </div>
      <div>
        <Label>Share of the portfolio's risk</Label>
        <Bars rows={rows(contributions)} format={signedPercent} domain={domain} stagger={40} />
      </div>
    </Columns>
  );
}
