/**
 * The Minimum-Norm portfolio, w = Bᵀ(BBᵀ)⁻¹e_k with B factors × stocks, for the factor chosen
 * in step 5:
 *   0 B  ·  1 BBᵀ  ·  2 the target e_k  ·  3 solve for ν  ·  4 w = Bᵀν  ·  5 check Bw = e_k.
 */
import { T } from "../../components/Formula";
import { decimal, signedDecimal, signedPercent } from "../../lib/format";
import { Bars, Columns, Equation, Label, Matrix, Passed, Scene, useStepper } from "../stage";
import { firstRows, type AnimationProps } from "./types";

export function MinNormAnimation({ result, selection, phase }: AnimationProps) {
  const tickers = result.sample.tickers;
  const factors = result.factors.names;
  const B = result.factors.loadings;
  const k = Math.min(selection.factorIndex, result.minNorm.length - 1);
  const portfolio = result.minNorm[k];
  const target = factors[k];
  const factorRows = (values: number[]) =>
    factors.map((name, i) => ({
      label: name,
      value: values[i],
      tone: i === k ? ("accent" as const) : undefined,
    }));

  if (phase === 0) {
    return (
      <Scene>
        <Equation>
          minimise&nbsp; <T>w</T>w &nbsp; subject to &nbsp; Bw = e<sub>k</sub>
        </Equation>
        <Label>B: one row per factor, one column per stock</Label>
        <Matrix
          rowLabels={factors}
          colLabels={tickers}
          values={B}
          format={(v) => decimal(v, 2)}
          stagger={10}
        />
      </Scene>
    );
  }

  if (phase === 1) {
    return (
      <Scene>
        <Equation>
          B<T>B</T> &nbsp;({factors.length} × {factors.length})
        </Equation>
        <Label>How the factor rows of B overlap across the {tickers.length} stocks</Label>
        <Matrix
          rowLabels={factors}
          colLabels={factors}
          values={portfolio.gram}
          format={(v) => decimal(v, 2)}
          stagger={40}
        />
      </Scene>
    );
  }

  if (phase === 2 || phase === 3) {
    const solved = phase === 3;
    return (
      <Scene>
        <Equation>
          {solved ? (
            <>
              (B<T>B</T>) ν = e<sub>k</sub> &nbsp;⟹&nbsp; ν
            </>
          ) : (
            <>
              e<sub>k</sub>: exposure 1 to {target}, 0 to the others
            </>
          )}
        </Equation>
        <Columns>
          <div>
            <Label>Target e_k</Label>
            <Bars
              rows={factorRows(factors.map((_, i) => (i === k ? 1 : 0)))}
              format={(v) => decimal(v, 0)}
              domain={1}
            />
          </div>
          <div>
            <Label>
              {solved ? "Multipliers ν (one per factor)" : "Multipliers ν: not solved yet"}
            </Label>
            <Bars
              rows={factorRows(solved ? portfolio.multipliers : factors.map(() => 0))}
              format={(v) => signedDecimal(v, 3)}
              domain={Math.max(...portfolio.multipliers.map(Math.abs))}
              stagger={120}
            />
          </div>
        </Columns>
      </Scene>
    );
  }

  if (phase === 4) return <WeightsFromColumns result={result} k={k} />;

  const exact = portfolio.checks.slice(0, 2).every((check) => check.passed);
  return (
    <Scene>
      <Equation>
        Bw = e<sub>k</sub>
      </Equation>
      <Label>The portfolio's exposure to each factor</Label>
      <Bars
        rows={factorRows(portfolio.exposures)}
        format={(v) => decimal(v, 2)}
        domain={1}
        stagger={120}
      />
      {exact && (
        <Passed>
          Exposure to {target} is exactly 1 and to every other factor 0 (
          {portfolio.checks[1].detail})
        </Passed>
      )}
    </Scene>
  );
}

/** w = Bᵀν: stock by stock, its column of B (highlighted) becomes its weight. */
function WeightsFromColumns({ result, k }: { result: AnimationProps["result"]; k: number }) {
  const tickers = firstRows(result.sample.tickers);
  const portfolio = result.minNorm[k];
  const current = useStepper(tickers.length + 1, 380);
  const rows = tickers.map((ticker, i) => ({
    label: ticker,
    value: i < current ? portfolio.weights[i] : 0,
    tone: i === current - 1 ? ("accent" as const) : undefined,
  }));
  return (
    <Scene>
      <Equation>
        w = <T>B</T>ν &nbsp;(no budget constraint: the weights need not sum to 1)
      </Equation>
      <Label>B, column by column: each stock's loadings</Label>
      <Matrix
        rowLabels={result.factors.names}
        colLabels={tickers}
        values={result.factors.loadings.map((row) => row.slice(0, tickers.length))}
        format={(v) => decimal(v, 2)}
        highlight={(_, column) => column === current - 1}
      />
      <Label>Weights w</Label>
      <Bars
        rows={rows}
        format={signedPercent}
        domain={Math.max(...portfolio.weights.map(Math.abs))}
      />
    </Scene>
  );
}
