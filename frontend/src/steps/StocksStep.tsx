/** Step 1 — choose the stocks the portfolio may hold. */
import { useAnalysis } from "../analysis/AnalysisContext";
import { Button } from "../components/Button";
import { LoadingBar } from "../components/LoadingBar";
import { Notice } from "../components/Notice";
import { Panel } from "../components/Panel";
import { TickerInput } from "../components/TickerInput";
import { StepFrame } from "../layout/StepFrame";

export function StocksStep() {
  const { meta, metaError, inputs, updateInputs } = useAnalysis();

  if (!meta) {
    return (
      <StepFrame number={1} blocked="Loading…">
        {metaError ? (
          <Notice level="critical" title="The settings could not be loaded">
            {metaError}
          </Notice>
        ) : (
          <LoadingBar label="Loading the defaults…" />
        )}
      </StepFrame>
    );
  }

  const { minTickers, maxTickers } = meta.limits;
  const count = inputs.tickers.length;

  return (
    <StepFrame
      number={1}
      blocked={count < minTickers ? `Add at least ${minTickers} stocks to continue.` : undefined}
    >
      <Panel
        title="Your stocks"
        help="ticker"
        subtitle={`${count} chosen · at least ${minTickers}, at most ${maxTickers}`}
        actions={
          <Button
            size="sm"
            variant="quiet"
            icon="refresh"
            onClick={() => updateInputs({ tickers: meta.defaultTickers })}
          >
            Default stocks
          </Button>
        }
      >
        <TickerInput
          tickers={inputs.tickers}
          maxTickers={maxTickers}
          onChange={(tickers) => updateInputs({ tickers })}
        />
      </Panel>
      <Notice level="info" title="Tip: mix industries">
        Stocks from different industries move less closely together, which lets the optimiser remove
        more risk. The default list mixes technology, banking, energy, health care and consumer
        staples.
      </Notice>
    </StepFrame>
  );
}
