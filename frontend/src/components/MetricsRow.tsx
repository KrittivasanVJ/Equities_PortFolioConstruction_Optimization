import type { Metrics } from "../api/types";
import { decimal, multiple, percent } from "../lib/format";
import { Term } from "./Help";
import { StatRow, StatTile } from "./StatTile";
import { ReturnValue } from "./ReturnValue";

/** The eight headline measures of one portfolio, each with its definition on hover. */
export function MetricsRow({ metrics }: { metrics: Metrics }) {
  const confidence = percent(metrics.confidence, 0);
  return (
    <StatRow>
      <StatTile
        label={<Term term="expectedReturn">Expected return</Term>}
        value={<ReturnValue value={metrics.expectedReturn} />}
        caption="per year, in-sample"
      />
      <StatTile
        label={<Term term="volatility">Volatility</Term>}
        value={percent(metrics.volatility)}
        caption="per year"
      />
      <StatTile
        label={<Term term="sharpe">Sharpe ratio</Term>}
        value={metrics.sharpeRatio === null ? "—" : decimal(metrics.sharpeRatio)}
        caption="return above T-bills per unit of risk"
      />
      <StatTile
        label={<Term term="valueAtRisk">Value-at-Risk</Term>}
        value={percent(metrics.valueAtRisk, 2)}
        caption={`1 day, ${confidence}: loss exceeded on 1 day in 20`}
      />
      <StatTile
        label={<Term term="expectedShortfall">Expected shortfall</Term>}
        value={percent(metrics.expectedShortfall, 2)}
        caption={`1 day, average of the worst ${percent(1 - metrics.confidence, 0)}`}
      />
      <StatTile
        label={<Term term="maxDrawdown">Max drawdown</Term>}
        value={percent(metrics.maxDrawdown)}
        caption="largest peak-to-low fall"
      />
      <StatTile
        label={<Term term="grossLeverage">Gross leverage</Term>}
        value={multiple(metrics.grossLeverage)}
        caption={`${metrics.shortPositions} short position${metrics.shortPositions === 1 ? "" : "s"}`}
      />
      <StatTile
        label={<Term term="netExposure">Net exposure</Term>}
        value={percent(metrics.netExposure)}
        caption="sum of the weights"
      />
    </StatRow>
  );
}
