/** Step 4 — the three inputs of the formulas: μ, Σ and the factor loadings B. */
import { CodeButton } from "../code/CodeButton";
import { useResult } from "../analysis/AnalysisContext";
import { CorrelationHeatmap } from "../charts/CorrelationHeatmap";
import { ChartCard } from "../components/ChartCard";
import { DataTable } from "../components/DataTable";
import { Formula, Frac, Scientific, Where } from "../components/Formula";
import { Term } from "../components/Help";
import { Panel } from "../components/Panel";
import { StatRow, StatTile } from "../components/StatTile";
import { decimal, longDate, percent, signedDecimal } from "../lib/format";
import { StepFrame } from "../layout/StepFrame";
import styles from "./steps.module.css";
import { ReturnValue } from "../components/ReturnValue";

export function EstimatesStep() {
  const result = useResult();
  const { assets, estimates, factors, sample } = result;
  const tickers = sample.tickers;
  const safe = estimates.conditionNumber < 1e10;

  return (
    <StepFrame number={4}>
      {/* μ and σ */}
      <Panel
        title="Expected return μ and volatility σ of each stock"
        help="expectedReturn"
        subtitle="Per year, measured over the chosen window (in-sample)."
        actions={<CodeButton topic="moments" />}
      >
        <div className={styles.twoColumns}>
          <DataTable
            caption="Expected return and volatility per stock"
            rows={assets}
            rowKey={(a) => a.ticker}
            columns={[
              { key: "ticker", header: "Stock", render: (a) => a.ticker },
              {
                key: "mu",
                header: <Term term="expectedReturn">Expected return</Term>,
                align: "right",
                render: (a) => <ReturnValue value={a.expectedReturn} />,
              },
              {
                key: "sigma",
                header: <Term term="volatility">Volatility</Term>,
                align: "right",
                render: (a) => percent(a.volatility),
              },
              {
                key: "ratio",
                header: <Term term="returnPerRisk">Return / risk</Term>,
                align: "right",
                render: (a) => decimal(a.returnPerRisk),
              },
            ]}
          />
          <div className={styles.stack}>
            <Formula caption="Sample mean and standard deviation of the T daily returns, then annualised.">
              μ<sub>i</sub> = 252 × <Frac num="1" den="T" /> Σ<sub>t</sub> r<sub>t,i</sub>
              &nbsp;&nbsp;&nbsp; σ<sub>i</sub> = √252 × sd(r<sub>i</sub>)
            </Formula>
            <p className={styles.muted}>
              Expected returns are measured far less precisely than volatilities, which is why the
              mean-variance portfolio (which uses μ) moves much more than the GMVP (which does not)
              when the window changes.
            </p>
          </div>
        </div>
      </Panel>

      {/* Σ */}
      <ChartCard
        title="How the stocks move together: correlations"
        help="correlation"
        subtitle="The covariance matrix Σ rescaled to −1…+1. Blue pairs move together; grey pairs are unrelated."
        chart={<CorrelationHeatmap tickers={tickers} matrix={estimates.correlation} />}
        table={
          <DataTable
            caption="Correlation matrix"
            rows={tickers.map((t, i) => ({ ticker: t, row: estimates.correlation[i] }))}
            rowKey={(r) => r.ticker}
            columns={[
              { key: "ticker", header: "", render: (r) => r.ticker },
              ...tickers.map((t, j) => ({
                key: t,
                header: t,
                align: "right" as const,
                render: (r: { row: number[] }) => decimal(r.row[j]),
              })),
            ]}
          />
        }
        footer={
          <>
            Σ itself holds covariances: Σ<sub>ij</sub> = ρ<sub>ij</sub> σ<sub>i</sub> σ<sub>j</sub>{" "}
            (daily). The GMVP and the mean-variance portfolio are built from Σ.
          </>
        }
      />

      <StatRow>
        <StatTile
          label={<Term term="conditionNumber">Condition number of Σ</Term>}
          value={
            estimates.conditionNumber < 1e5 ? (
              decimal(estimates.conditionNumber, 1)
            ) : (
              <Scientific value={estimates.conditionNumber} digits={1} />
            )
          }
          caption={safe ? "Numerically safe to solve" : "High: weights are sensitive to the data"}
        />
        <StatTile
          label={<Term term="riskFree">Risk-free rate</Term>}
          value={percent(factors.riskFreeRate, 2)}
          caption="average one-month T-bill, per year"
        />
        <StatTile
          label="Factor regressions"
          value={`${factors.days} days`}
          caption={`${longDate(factors.start)} – ${longDate(factors.end)}`}
        />
      </StatRow>

      {/* B */}
      <Panel
        title={`Factor loadings B (${factors.modelName})`}
        help="factorLoading"
        subtitle="One regression per stock. Row k holds every stock's loading on factor k and column i is stock i, as the professor writes B; the Minimum-Norm portfolio is built from this matrix."
        actions={<CodeButton topic="factors" />}
      >
        <div className={styles.stack}>
          <DataTable
            caption="The factor-loading matrix B with robust t-statistics, and each stock's R²"
            rows={[
              ...factors.names.map((name, k) => ({ key: name, label: <>{name}</>, k })),
              { key: "r2", label: <Term term="rSquared">R²</Term>, k: -1 },
            ]}
            rowKey={(r) => r.key}
            columns={[
              { key: "factor", header: "Factor", render: (r) => <strong>{r.label}</strong> },
              ...tickers.map((ticker, i) => ({
                key: ticker,
                header: ticker,
                align: "right" as const,
                render: (r: { k: number }) =>
                  r.k < 0 ? (
                    percent(factors.rSquared[i], 0)
                  ) : (
                    <>
                      <strong>{signedDecimal(factors.loadings[r.k][i])}</strong>{" "}
                      <span className={styles.muted}>(t {decimal(factors.tStats[r.k][i], 1)})</span>
                    </>
                  ),
              })),
            ]}
          />
          <Formula caption="Each stock's daily log return regressed on the five factors with an intercept (ordinary least squares), as the professor specified. RF is not subtracted.">
            R<sub>t,i</sub> = α<sub>i</sub> + β<sub>i</sub>·MKT<sub>t</sub> + s<sub>i</sub>·SMB
            <sub>t</sub> + h<sub>i</sub>·HML<sub>t</sub> + r<sub>i</sub>·RMW
            <sub>t</sub> + c<sub>i</sub>·CMA<sub>t</sub> + ε<sub>t,i</sub>
          </Formula>
          <Where
            items={[
              ["R", "the daily log return, ln(1 + r) = ln(Pₜ / Pₜ₋₁)"],
              ...factors.names.map((name, k): [string, string] => [name, factors.descriptions[k]]),
            ]}
          />
          <p className={styles.muted}>
            In parentheses: <Term term="tStat">t-statistics</Term> with heteroskedasticity-robust
            standard errors. Beyond about ±2 a loading is reliably different from zero.
          </p>
        </div>
      </Panel>
    </StepFrame>
  );
}
