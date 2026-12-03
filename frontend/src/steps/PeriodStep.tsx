/** Step 2 — choose the history window and the factor model, then build the portfolios. */
import { useNavigate } from "react-router";
import { useAnalysis } from "../analysis/AnalysisContext";
import type { FactorModelId } from "../api/types";
import { Button } from "../components/Button";
import { Term } from "../components/Help";
import { LoadingBar } from "../components/LoadingBar";
import { Notice } from "../components/Notice";
import { Panel } from "../components/Panel";
import { SegmentedControl } from "../components/SegmentedControl";
import { integer, longDate } from "../lib/format";
import { StepFrame } from "../layout/StepFrame";
import styles from "./steps.module.css";

/** Today as YYYY-MM-DD in the user's time zone. */
function todayIso(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

function yearsBefore(iso: string, years: number): string {
  const [y, m, d] = iso.split("-");
  return `${Number(y) - years}-${m}-${d}`;
}

/** Roughly how many trading days a calendar range holds (252 per 365 days). */
function approxTradingDays(start: string, end: string): number {
  const days = (Date.parse(end) - Date.parse(start)) / 86_400_000;
  return Math.max(0, Math.round((days * 252) / 365));
}

export function PeriodStep() {
  const { meta, inputs, updateInputs, run, running, error, result, stale } = useAnalysis();
  const navigate = useNavigate();
  if (!meta)
    return (
      <StepFrame number={2} blocked="Loading…">
        {null}
      </StepFrame>
    );

  const today = todayIso();
  const presets = [
    { label: "Course default · 2021–2025", start: meta.defaultStart, end: meta.defaultEnd },
    { label: "Last 3 years", start: yearsBefore(today, 3), end: today },
    { label: "Last 5 years", start: yearsBefore(today, 5), end: today },
    { label: "Last 10 years", start: yearsBefore(today, 10), end: today },
  ];
  const model = meta.factorModels.find((m) => m.id === inputs.factorModel) ?? meta.factorModels[0];
  const days = approxTradingDays(inputs.start, inputs.end);

  const problem =
    inputs.tickers.length < meta.limits.minTickers
      ? `Choose at least ${meta.limits.minTickers} stocks in step 1.`
      : !inputs.start || !inputs.end
        ? "Choose a start and an end date."
        : inputs.start >= inputs.end
          ? "The start date must be before the end date."
          : inputs.start > today
            ? "The start date cannot be in the future."
            : days < meta.limits.minTradingDays
              ? `Choose at least ${meta.limits.minTradingDays} trading days (about three months).`
              : null;

  const build = async () => {
    if (await run()) navigate("/step/3");
  };

  const upToDate = result !== null && !stale;

  return (
    <StepFrame
      number={2}
      primary={
        upToDate
          ? { label: "Next: Look at the data", onClick: () => navigate("/step/3") }
          : {
              label: "Build the portfolios",
              onClick: build,
              disabled: Boolean(problem),
              busy: running,
            }
      }
      blocked={problem ?? undefined}
    >
      <Panel
        title="History window"
        subtitle="Prices from this window are used to estimate returns, risk and factor loadings."
      >
        <div className={styles.presets}>
          {presets.map((preset) => {
            const active = preset.start === inputs.start && preset.end === inputs.end;
            return (
              <button
                key={preset.label}
                type="button"
                className={active ? `${styles.preset} ${styles.presetActive}` : styles.preset}
                aria-pressed={active}
                onClick={() => updateInputs({ start: preset.start, end: preset.end })}
              >
                {preset.label}
              </button>
            );
          })}
        </div>
        <div className={styles.dates}>
          <label className={styles.dateField}>
            <span>Start date</span>
            <input
              type="date"
              value={inputs.start}
              max={today}
              onChange={(e) => updateInputs({ start: e.target.value })}
            />
          </label>
          <label className={styles.dateField}>
            <span>End date (included)</span>
            <input
              type="date"
              value={inputs.end}
              onChange={(e) => updateInputs({ end: e.target.value })}
            />
          </label>
          <p className={styles.dateHint}>
            About <strong>{integer(days)}</strong> <Term term="tradingDays">trading days</Term>
          </p>
        </div>
      </Panel>

      <Panel
        title="Factor model"
        help="factor"
        subtitle="Used to measure each stock's factor loadings, which the Minimum-Norm portfolio needs."
      >
        <SegmentedControl<FactorModelId>
          label="Factor model"
          value={inputs.factorModel}
          onChange={(factorModel) => updateInputs({ factorModel })}
          options={meta.factorModels.map((m) => ({
            value: m.id,
            label: m.name,
            description: `${m.factors.length} factors`,
          }))}
        />
        <ul className={styles.factorList}>
          {model.factors.map((factor) => (
            <li key={factor.id}>
              <strong>{factor.id}</strong>
              <span>{factor.description}</span>
            </li>
          ))}
        </ul>
        {inputs.end > model.dataEnd && (
          <Notice level="info" title="Factor data ends earlier">
            The Fama-French data runs to {longDate(model.dataEnd)}. Factor loadings will use the
            days up to then; the other portfolios use the whole window.
          </Notice>
        )}
      </Panel>

      <Panel title="What will be built">
        <p className={styles.summary}>
          <strong>{inputs.tickers.length} stocks</strong> ({inputs.tickers.join(", ")}) from{" "}
          <strong>{inputs.start ? longDate(inputs.start) : "…"}</strong> to{" "}
          <strong>{inputs.end ? longDate(inputs.end) : "…"}</strong>, with the{" "}
          <strong>{model.name}</strong> model. One run builds all three portfolios, for every risk
          aversion λ and every factor, so you can switch between them instantly afterwards.
        </p>
        {running && <LoadingBar label="Downloading prices and building the portfolios…" />}
        {error && !running && (
          <Notice
            level="critical"
            title="The portfolios could not be built"
            action={
              <Button size="sm" onClick={build}>
                Try again
              </Button>
            }
          >
            {error}
          </Notice>
        )}
        {upToDate && !running && (
          <Notice level="success" title="Built">
            The portfolios for these inputs are ready. Change any input above to build again.
          </Notice>
        )}
      </Panel>
    </StepFrame>
  );
}
