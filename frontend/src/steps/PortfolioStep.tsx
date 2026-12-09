/** Step 5 — build one portfolio: choose the method, read its formula, see and verify the result. */
import { CodeButton } from "../code/CodeButton";
import { useAnalysis, useResult } from "../analysis/AnalysisContext";
import { METHOD_ORDER, METHODS, selectedPortfolio } from "../analysis/selectors";
import type { Method } from "../api/types";
import { CheckList } from "../components/CheckList";
import { DataTable } from "../components/DataTable";
import { MetricsRow } from "../components/MetricsRow";
import { Panel } from "../components/Panel";
import { SegmentedControl } from "../components/SegmentedControl";
import { riskAversion, signedPercent } from "../lib/format";
import { StepFrame } from "../layout/StepFrame";
import { MethodExplainer } from "./MethodExplainer";
import { ExposuresCard, FrontierCard, RiskContributionCard, WeightsCard } from "./portfolioCards";
import styles from "./steps.module.css";

export function PortfolioStep() {
  const result = useResult();
  const { selection, select } = useAnalysis();
  const portfolio = selectedPortfolio(result, selection);
  const tickers = result.sample.tickers;
  const method = selection.method;

  return (
    <StepFrame number={5}>
      <SegmentedControl<Method>
        label="Portfolio method"
        size="lg"
        value={method}
        onChange={(next) => select({ method: next })}
        options={METHOD_ORDER.map((m) => ({
          value: m,
          label: METHODS[m].name,
          description: METHODS[m].short,
        }))}
      />

      <MethodExplainer result={result} selection={selection} select={select} />

      <MetricsRow metrics={portfolio.metrics} />

      <div className={styles.twoColumns}>
        <WeightsCard tickers={tickers} weights={portfolio.weights} />
        <Panel
          title="Verification"
          subtitle="Each check tests a property the formula guarantees, on the actual numbers."
          actions={<CodeButton topic="checks" label="How" />}
        >
          <CheckList checks={portfolio.checks} heading="This portfolio" />
        </Panel>
      </div>

      {method === "minNorm" && (
        <ExposuresCard
          names={result.factors.names}
          exposures={portfolio.exposures}
          targetIndex={selection.factorIndex}
        />
      )}

      {method === "gmvp" && (
        <>
          <RiskContributionCard
            tickers={tickers}
            weights={portfolio.weights}
            contributions={portfolio.riskContributions}
          />
          <FrontierCard result={result} selection={selection} showSelected={false} />
        </>
      )}

      {method === "meanVariance" && (
        <>
          <FrontierCard result={result} selection={selection} showSelected />
          <Panel
            title="The same weights, built from two parts"
            help="tilt"
            subtitle={
              <>
                w(λ) = w<sub>GMVP</sub> + z / λ, shown at λ ={" "}
                {riskAversion(result.meanVariance.points[selection.lambdaIndex].riskAversion)}.
                Expected returns enter only through the tilt z, whose weights add up to zero.
              </>
            }
          >
            <DataTable
              caption="Decomposition of the mean-variance weights"
              rows={tickers.map((ticker, i) => ({ ticker, i }))}
              rowKey={(r) => r.ticker}
              columns={[
                { key: "stock", header: "Stock", render: (r) => r.ticker },
                {
                  key: "gmvp",
                  header: "GMVP weight",
                  align: "right",
                  render: (r) => signedPercent(result.gmvp.weights[r.i]),
                },
                {
                  key: "tilt",
                  header: "+ tilt z / λ",
                  align: "right",
                  render: (r) =>
                    signedPercent(
                      result.meanVariance.tilt[r.i] /
                        result.meanVariance.points[selection.lambdaIndex].riskAversion,
                    ),
                },
                {
                  key: "total",
                  header: "= weight",
                  align: "right",
                  render: (r) => <strong>{signedPercent(portfolio.weights[r.i])}</strong>,
                },
              ]}
            />
          </Panel>
        </>
      )}
    </StepFrame>
  );
}
