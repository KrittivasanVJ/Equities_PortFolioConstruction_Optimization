/** Step 6 — the three portfolios side by side, against the equal-weight benchmark, with all checks. */
import { CodeButton } from "../code/CodeButton";
import { Link } from "react-router";
import type { ReactNode } from "react";
import { useAnalysis, useResult } from "../analysis/AnalysisContext";
import { METHOD_ORDER, METHODS, portfolioLabel, selectedPortfolio } from "../analysis/selectors";
import type { Metrics, Portfolio } from "../api/types";
import { CheckList } from "../components/CheckList";
import { DataTable } from "../components/DataTable";
import { Term } from "../components/Help";
import { Notice } from "../components/Notice";
import { Panel } from "../components/Panel";
import type { GlossaryKey } from "../content/glossary";
import { decimal, multiple, percent, signedPercent } from "../lib/format";
import { StepFrame } from "../layout/StepFrame";
import { FrontierCard } from "./portfolioCards";
import styles from "./steps.module.css";
import { ReturnValue } from "../components/ReturnValue";

interface MetricRow {
  term: GlossaryKey;
  label: string;
  value: (m: Metrics) => ReactNode;
}

const METRIC_ROWS: MetricRow[] = [
  {
    term: "expectedReturn",
    label: "Expected return",
    value: (m) => <ReturnValue value={m.expectedReturn} />,
  },
  { term: "volatility", label: "Volatility", value: (m) => percent(m.volatility) },
  {
    term: "sharpe",
    label: "Sharpe ratio",
    value: (m) => (m.sharpeRatio === null ? "—" : decimal(m.sharpeRatio)),
  },
  {
    term: "valueAtRisk",
    label: "Value-at-Risk (1 day, 95%)",
    value: (m) => percent(m.valueAtRisk, 2),
  },
  {
    term: "expectedShortfall",
    label: "Expected shortfall (1 day, 95%)",
    value: (m) => percent(m.expectedShortfall, 2),
  },
  { term: "maxDrawdown", label: "Max drawdown", value: (m) => percent(m.maxDrawdown) },
  { term: "grossLeverage", label: "Gross leverage", value: (m) => multiple(m.grossLeverage) },
  { term: "netExposure", label: "Net exposure", value: (m) => percent(m.netExposure) },
];

export function CompareStep() {
  const result = useResult();
  const { selection } = useAnalysis();
  const tickers = result.sample.tickers;

  const columns: { key: string; label: string; portfolio: Portfolio }[] = [
    ...METHOD_ORDER.map((method) => ({
      key: method,
      label: portfolioLabel(result, selection, method),
      portfolio: selectedPortfolio(result, selection, method),
    })),
    { key: "equal", label: "Equal weight", portfolio: result.equalWeight },
  ];

  return (
    <StepFrame number={6}>
      <Notice level="info" title="What is being compared">
        The Minimum-Norm portfolio targets{" "}
        <strong>{result.factors.names[selection.factorIndex]}</strong> and the mean-variance
        portfolio uses{" "}
        <strong>
          λ = {decimal(result.meanVariance.points[selection.lambdaIndex].riskAversion, 1)}
        </strong>
        , as chosen in <Link to="/step/5">step 5</Link>. All figures are{" "}
        <Term term="inSample">in-sample</Term>.
      </Notice>

      <Panel title="Side by side" subtitle="Per year unless marked 1 day.">
        <DataTable
          caption="Metrics of the three portfolios and the equal-weight benchmark"
          rows={METRIC_ROWS}
          rowKey={(r) => r.label}
          columns={[
            {
              key: "metric",
              header: "Measure",
              render: (r) => <Term term={r.term}>{r.label}</Term>,
            },
            ...columns.map((c) => ({
              key: c.key,
              header: c.label,
              align: "right" as const,
              render: (r: MetricRow) => r.value(c.portfolio.metrics),
            })),
          ]}
        />
      </Panel>

      <Panel title="Weights side by side" help="weight">
        <DataTable
          caption="Weights of each portfolio"
          rows={tickers.map((ticker, i) => ({ ticker, i }))}
          rowKey={(r) => r.ticker}
          columns={[
            { key: "stock", header: "Stock", render: (r) => r.ticker },
            ...columns.map((c) => ({
              key: c.key,
              header: c.label,
              align: "right" as const,
              render: (r: { i: number }) => signedPercent(c.portfolio.weights[r.i]),
            })),
          ]}
        />
      </Panel>

      <FrontierCard result={result} selection={selection} showSelected />
      <p className={styles.muted}>
        The Minimum-Norm portfolio is not on this chart: it is not fully invested (its weights need
        not add up to 100%), while the chart compares fully invested portfolios.
      </p>

      <Panel
        title="Every check, for every portfolio"
        subtitle="Computed by the server on the actual weights."
        actions={<CodeButton topic="checks" label="How they are checked" />}
      >
        <div className={styles.checksGrid}>
          {METHOD_ORDER.map((method) => (
            <CheckList
              key={method}
              checks={selectedPortfolio(result, selection, method).checks}
              heading={METHODS[method].name}
            />
          ))}
        </div>
      </Panel>

      <Panel title="Which portfolio answers which question">
        <ul className={styles.choiceList}>
          {METHOD_ORDER.map((method) => (
            <li key={method}>
              <strong>{METHODS[method].name}.</strong> {METHODS[method].question}
            </li>
          ))}
        </ul>
      </Panel>
    </StepFrame>
  );
}
