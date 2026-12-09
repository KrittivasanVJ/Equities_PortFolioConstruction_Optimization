/**
 * μ and Σ from the daily returns:
 *   0 the returns table  ·  1 μ, the column averages  ·  2 one entry of Σ  ·  3 the whole Σ.
 *
 * The table shows the first days of the sample; μ and Σ are the server's values over all days.
 * The products in phase 2 illustrate the formula on those first days only.
 */
import { decimal, longDate, percent, signedDecimal } from "../../lib/format";
import { Equation, Label, Matrix, Readout, Scene } from "../stage";
import type { AnimationProps } from "./types";

const MAX_COLUMNS = 8;

export function MomentsAnimation({ result, phase }: AnimationProps) {
  const { preview, days } = result.sample;
  const tickers = result.sample.tickers.slice(0, MAX_COLUMNS);
  const dates = preview.dates.slice(1).map(longDate); // one date per return
  const returnsTable = dates.map((_, t) =>
    tickers.map((ticker) => preview.returns[ticker][t] * 100),
  );
  const mu = result.estimates.meanDaily;
  const Sigma = result.estimates.covarianceDaily;
  const hidden = result.sample.tickers.length - tickers.length;

  const table = (
    <>
      <Label>
        Daily returns in % · the first {dates.length} of {days.toLocaleString("en-US")} days
        {hidden > 0 && ` · first ${MAX_COLUMNS} stocks`}
      </Label>
      <Matrix
        rowLabels={dates}
        colLabels={tickers}
        values={returnsTable}
        format={(v) => signedDecimal(v, 2)}
        palette="returns"
        stagger={8}
      />
    </>
  );

  if (phase === 0) return <Scene>{table}</Scene>;

  if (phase === 1) {
    return (
      <Scene>
        <Equation>μ̂ᵢ = (1/T) Σₜ rₜ,ᵢ &nbsp;(T = {days.toLocaleString("en-US")} days)</Equation>
        {table}
        <Label>μ: the average daily return of each stock over all days, in %</Label>
        <Matrix
          rowLabels={["μ"]}
          colLabels={tickers}
          values={[tickers.map((_, i) => mu[i] * 100)]}
          format={(v) => signedDecimal(v, 3)}
          palette="returns"
          highlight={() => true}
        />
      </Scene>
    );
  }

  if (phase === 2) return <CovarianceEntry result={result} />;

  return (
    <Scene>
      <Equation>Σ: variances on the diagonal, covariances off it (daily, × 10⁻⁴)</Equation>
      <Matrix
        rowLabels={result.sample.tickers}
        colLabels={result.sample.tickers}
        values={Sigma.map((row) => row.map((v) => v * 1e4))}
        format={(v) => decimal(v, 1)}
        showValues={result.sample.tickers.length <= 8}
        highlight={(r, c) => r === c}
        stagger={10}
      />
      <Readout
        name={`Volatility of ${result.sample.tickers[0]} per year = √(Σ₁₁ × 252)`}
        value={percent(Math.sqrt(Sigma[0][0] * 252))}
      />
    </Scene>
  );
}

/** Σ₁₂ for the first two stocks: the average product of their de-meaned returns. */
function CovarianceEntry({ result }: { result: AnimationProps["result"] }) {
  const [a, b] = result.sample.tickers;
  const { preview } = result.sample;
  const mu = result.estimates.meanDaily;
  const dates = preview.dates.slice(1).map(longDate);
  const correlation = result.estimates.correlation[0][1];
  const rows = dates.map((_, t) => {
    const da = (preview.returns[a][t] - mu[0]) * 100;
    const db = (preview.returns[b][t] - mu[1]) * 100;
    return [da, db, da * db];
  });
  return (
    <Scene>
      <Equation>Σ̂ᵢⱼ = 1/(T − 1) Σₜ (rₜ,ᵢ − μ̂ᵢ)(rₜ,ⱼ − μ̂ⱼ)</Equation>
      <Label>
        {a} and {b} on the first days: de-meaned returns (%) and their product
      </Label>
      <Matrix
        rowLabels={dates}
        colLabels={[`${a} − μ`, `${b} − μ`, "product"]}
        values={rows}
        format={(v) => signedDecimal(v, 2)}
        highlight={(_, c) => c === 2}
        stagger={20}
      />
      <Readout
        name={`Σ for ${a} and ${b}, over all days (× 10⁻⁴)`}
        value={decimal(result.estimates.covarianceDaily[0][1] * 1e4, 2)}
      />
      <Equation muted>
        Correlation {decimal(correlation, 2)}: {a} and {b} {togetherness(correlation)}.
      </Equation>
    </Scene>
  );
}

function togetherness(correlation: number): string {
  if (correlation > 0.05) return "tend to move together";
  if (correlation < -0.05) return "tend to move in opposite directions";
  return "are nearly unrelated";
}
