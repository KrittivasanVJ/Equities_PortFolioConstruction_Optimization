/**
 * The cards that explain a portfolio, shared by steps 5 and 6. Each pairs a chart with a
 * table view and a one-line reading guide.
 */
import type { Analysis } from "../api/types";
import type { Selection } from "../analysis/AnalysisContext";
import { DivergingBars } from "../charts/DivergingBars";
import { FrontierChart, type MarkedPoint } from "../charts/FrontierChart";
import { ChartCard, Legend } from "../components/ChartCard";
import { DataTable } from "../components/DataTable";
import { percent, riskAversion, signedDecimal, signedPercent } from "../lib/format";
import { ReturnValue } from "../components/ReturnValue";

const LONG_SHORT_LEGEND = [
  { label: "Long: bought", color: "var(--color-positive)", shape: "square" as const },
  { label: "Short: borrowed and sold", color: "var(--color-negative)", shape: "square" as const },
];

// ------------------------------------------------------------------ weights
interface WeightsCardProps {
  tickers: string[];
  weights: number[];
  title?: string;
}

export function WeightsCard({ tickers, weights, title = "Portfolio weights" }: WeightsCardProps) {
  const total = weights.reduce((sum, w) => sum + w, 0);
  const rows = tickers.map((ticker, i) => ({ label: ticker, value: weights[i] }));
  return (
    <ChartCard
      title={title}
      help="weight"
      subtitle="The share of the money in each stock. Hover over a bar for its reading per $100."
      legend={<Legend items={LONG_SHORT_LEGEND} />}
      chart={
        <DivergingBars
          ariaLabel="Portfolio weights"
          data={rows}
          format={(v) => signedPercent(v)}
          describe={(d) => [
            {
              value: signedPercent(d.value),
              label: d.value < 0 ? "short position" : "long position",
            },
            {
              value: `$${Math.abs(d.value * 100).toFixed(2)}`,
              label: d.value < 0 ? "sold short per $100" : "invested per $100",
            },
          ]}
        />
      }
      table={
        <DataTable
          caption="Portfolio weights"
          rows={rows}
          rowKey={(r) => r.label}
          columns={[
            { key: "stock", header: "Stock", render: (r) => r.label },
            {
              key: "weight",
              header: "Weight",
              align: "right",
              render: (r) => signedPercent(r.value, 2),
            },
            {
              key: "per100",
              header: "Per $100",
              align: "right",
              render: (r) => `$${(r.value * 100).toFixed(2)}`,
            },
            { key: "side", header: "Position", render: (r) => (r.value < 0 ? "Short" : "Long") },
          ]}
        />
      }
      footer={`The weights add up to ${percent(total)}. Negative weights are short positions, which the guideline allows.`}
    />
  );
}

// ------------------------------------------------------------------ factor exposures
interface ExposuresCardProps {
  names: string[];
  exposures: number[];
  /** The factor the portfolio targets: its required exposure is 1, all others 0. */
  targetIndex?: number;
}

export function ExposuresCard({ names, exposures, targetIndex }: ExposuresCardProps) {
  const rows = names.map((name, k) => ({
    label: name,
    value: exposures[k],
    target: targetIndex === undefined ? undefined : k === targetIndex ? 1 : 0,
  }));
  return (
    <ChartCard
      title={
        <>
          Factor exposures B<sup>T</sup>w
        </>
      }
      help="factorExposure"
      subtitle={
        targetIndex === undefined ? (
          "The portfolio's loading on each factor: the weighted sum of its stocks' loadings."
        ) : (
          <>
            The black tick is the required exposure e<sub>k</sub>: 1 for the target factor and 0 for
            the others. Each bar ends exactly on its tick.
          </>
        )
      }
      legend={
        <Legend
          items={[
            { label: "Exposure", color: "var(--color-positive)", shape: "square" },
            ...(targetIndex === undefined
              ? []
              : [
                  { label: "Required exposure", color: "var(--color-ink)", shape: "line" as const },
                ]),
          ]}
        />
      }
      chart={
        <DivergingBars
          ariaLabel="Factor exposures"
          data={rows}
          format={(v) => signedDecimal(v)}
          describe={(d) => [
            { value: signedDecimal(d.value, 4), label: "exposure" },
            ...(d.target === undefined
              ? []
              : [{ value: signedDecimal(d.target, 0), label: "required" }]),
          ]}
        />
      }
      table={
        <DataTable
          caption="Factor exposures"
          rows={rows}
          rowKey={(r) => r.label}
          columns={[
            { key: "factor", header: "Factor", render: (r) => r.label },
            {
              key: "exposure",
              header: "Exposure",
              align: "right",
              render: (r) => signedDecimal(r.value, 6),
            },
            ...(targetIndex === undefined
              ? []
              : [
                  {
                    key: "target",
                    header: "Required",
                    align: "right" as const,
                    render: (r: { target?: number }) => String(r.target),
                  },
                ]),
          ]}
        />
      }
    />
  );
}

// ------------------------------------------------------------------ risk contributions
interface RiskContributionCardProps {
  tickers: string[];
  weights: number[];
  contributions: number[];
}

export function RiskContributionCard({
  tickers,
  weights,
  contributions,
}: RiskContributionCardProps) {
  const rows = tickers.map((ticker, i) => ({
    label: ticker,
    value: contributions[i],
    weight: weights[i],
  }));
  return (
    <ChartCard
      title="Share of the risk from each stock"
      help="riskContribution"
      subtitle="For the GMVP every stock adds the same marginal risk, so each stock's share of the risk equals its weight."
      chart={
        <DivergingBars
          ariaLabel="Risk contributions"
          data={rows}
          format={(v) => signedPercent(v)}
          describe={(d) => {
            const weight = rows.find((r) => r.label === d.label)?.weight ?? 0;
            return [
              { value: signedPercent(d.value), label: "of the portfolio's variance" },
              { value: signedPercent(weight), label: "weight" },
            ];
          }}
        />
      }
      table={
        <DataTable
          caption="Risk contributions"
          rows={rows}
          rowKey={(r) => r.label}
          columns={[
            { key: "stock", header: "Stock", render: (r) => r.label },
            {
              key: "contribution",
              header: "Risk contribution",
              align: "right",
              render: (r) => signedPercent(r.value, 2),
            },
            {
              key: "weight",
              header: "Weight",
              align: "right",
              render: (r) => signedPercent(r.weight, 2),
            },
          ]}
        />
      }
    />
  );
}

// ------------------------------------------------------------------ efficient frontier
interface FrontierCardProps {
  result: Analysis;
  selection: Selection;
  /** Show the selected mean-variance portfolio as "your portfolio". */
  showSelected: boolean;
}

export function FrontierCard({ result, selection, showSelected }: FrontierCardProps) {
  const selected = result.meanVariance.points[selection.lambdaIndex];
  const points: MarkedPoint[] = [
    ...result.assets.map((a) => ({
      label: a.ticker,
      volatility: a.volatility,
      expectedReturn: a.expectedReturn,
      kind: "stock" as const,
    })),
    { label: "Equal weight", kind: "equal", ...riskReturn(result.equalWeight.metrics) },
    { label: "GMVP", kind: "gmvp", ...riskReturn(result.gmvp.metrics) },
  ];
  if (showSelected) {
    points.push({
      label: `Mean-variance, λ = ${riskAversion(selected.riskAversion)}`,
      kind: "selected",
      ...riskReturn(selected.metrics),
    });
  }
  const frontier = result.meanVariance.points.map((p) => ({
    ...riskReturn(p.metrics),
    riskAversion: p.riskAversion,
  }));

  return (
    <ChartCard
      title="Efficient frontier"
      help="efficientFrontier"
      subtitle="Every λ gives one point on the blue line; together they are the best return for each level of risk. No grey random portfolio lies above it."
      legend={
        <Legend
          items={[
            { label: "Efficient frontier (all λ)", color: "var(--color-positive)", shape: "line" },
            {
              label: "Random fully invested portfolios",
              color: "var(--color-deemphasis)",
              shape: "dot",
            },
            { label: "Individual stocks", color: "var(--color-ink)", shape: "dot" },
            ...(showSelected
              ? [
                  {
                    label: "Selected portfolio",
                    color: "var(--color-accent)",
                    shape: "square" as const,
                  },
                ]
              : []),
          ]}
        />
      }
      chart={<FrontierChart frontier={frontier} random={result.randomPortfolios} points={points} />}
      table={
        <DataTable
          caption="Points on the frontier chart"
          rows={points
            .filter((p) => p.kind !== "stock")
            .concat(points.filter((p) => p.kind === "stock"))}
          rowKey={(p) => `${p.kind}-${p.label}`}
          columns={[
            { key: "label", header: "Portfolio", render: (p) => p.label },
            {
              key: "return",
              header: "Expected return",
              align: "right",
              render: (p) => <ReturnValue value={p.expectedReturn} />,
            },
            {
              key: "vol",
              header: "Volatility",
              align: "right",
              render: (p) => percent(p.volatility),
            },
          ]}
        />
      }
      footer="Moving the λ slider slides the selected portfolio along the frontier: smaller λ, more return and more risk."
    />
  );
}

function riskReturn(metrics: { volatility: number; expectedReturn: number }) {
  return { volatility: metrics.volatility, expectedReturn: metrics.expectedReturn };
}
