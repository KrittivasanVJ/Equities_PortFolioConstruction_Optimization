/**
 * For the chosen method: the question it answers, its optimisation problem and closed-form
 * solution, and the control the method needs (a factor, or the risk aversion λ).
 */
import { CodeButton } from "../code/CodeButton";
import type { Analysis, CodeTopic, Method } from "../api/types";
import type { Selection } from "../analysis/AnalysisContext";
import { METHODS } from "../analysis/selectors";
import { Formula, Frac, One, Scientific, SigmaInv, T, Where } from "../components/Formula";
import { Term } from "../components/Help";
import { Notice } from "../components/Notice";
import { Panel } from "../components/Panel";
import { SegmentedControl } from "../components/SegmentedControl";
import { decimal, multiple, percent, riskAversion } from "../lib/format";
import styles from "./steps.module.css";

interface MethodExplainerProps {
  result: Analysis;
  selection: Selection;
  select: (update: Partial<Selection>) => void;
}

const CODE: Record<Method, CodeTopic> = {
  minNorm: "min-norm",
  gmvp: "gmvp",
  meanVariance: "mean-variance",
};

const HELP: Record<Method, "minNorm" | "gmvp" | "meanVariance"> = {
  minNorm: "minNorm",
  gmvp: "gmvp",
  meanVariance: "meanVariance",
};

export function MethodExplainer({ result, selection, select }: MethodExplainerProps) {
  const method = selection.method;
  return (
    <Panel
      title={METHODS[method].name + " Portfolio"}
      help={HELP[method]}
      subtitle={METHODS[method].question}
      actions={<CodeButton topic={CODE[method]} />}
    >
      <div className={styles.methodHeader}>
        <div className={styles.stack}>
          {method === "gmvp" && <GmvpFormula />}
          {method === "meanVariance" && <MeanVarianceFormula />}
          {method === "minNorm" && <MinNormFormula />}
        </div>
        <div className={styles.control}>
          {method === "gmvp" && <GmvpFacts result={result} />}
          {method === "meanVariance" && (
            <RiskAversionControl result={result} selection={selection} select={select} />
          )}
          {method === "minNorm" && (
            <FactorControl result={result} selection={selection} select={select} />
          )}
        </div>
      </div>
    </Panel>
  );
}

// ------------------------------------------------------------------ formulas
function GmvpFormula() {
  return (
    <>
      <Formula caption="Minimise the portfolio's variance, subject to investing all the money.">
        min <T>w</T>Σw &nbsp; subject to &nbsp; <T>w</T>
        <One /> = 1
      </Formula>
      <Formula caption="Closed-form solution (no numerical search is needed).">
        w ={" "}
        <Frac
          num={
            <>
              <SigmaInv />
              <One />
            </>
          }
          den={
            <>
              <T>
                <One />
              </T>
              <SigmaInv />
              <One />
            </>
          }
        />
      </Formula>
      <Where
        items={[
          ["Σ", "covariance matrix of daily returns (step 4)"],
          [
            <One key="one" />,
            <>
              a vector of ones, so <T>w</T>
              <One /> is the sum of the weights
            </>,
          ],
        ]}
      />
    </>
  );
}

function MeanVarianceFormula() {
  return (
    <>
      <Formula caption="Maximise expected return minus a penalty for risk, subject to investing all the money.">
        max <T>w</T>μ − <Frac num="λ" den="2" /> <T>w</T>Σw &nbsp; subject to &nbsp; <T>w</T>
        <One /> = 1
      </Formula>
      <Formula caption="Closed-form solution, and the same weights written as the GMVP plus a tilt.">
        w = <Frac num="1" den="λ" /> <SigmaInv />
        (μ − γ<One />
        ), &nbsp; γ = <Frac num="A − λ" den="C" /> &nbsp; ⇔ &nbsp; w = w<sub>GMVP</sub> +{" "}
        <Frac num="z" den="λ" />
      </Formula>
      <Where
        items={[
          ["μ, Σ", "expected returns and covariance matrix (step 4)"],
          [
            "A, C",
            <>
              A ={" "}
              <T>
                <One />
              </T>
              <SigmaInv />μ and C ={" "}
              <T>
                <One />
              </T>
              <SigmaInv />
              <One />
            </>,
          ],
          [
            "z",
            <Term key="z" term="tilt">
              a zero-cost tilt towards higher expected return
            </Term>,
          ],
        ]}
      />
      <Notice level="info" title="Correction to the guideline">
        The guideline prints γ = ((1/λ)·A − 1)/C. With that value the weights add up to 100% only
        when λ = 1, so we use γ = (A − λ)/C, which follows from the budget constraint. The
        verification below confirms the weights sum to 1 for every λ.
      </Notice>
    </>
  );
}

function MinNormFormula() {
  return (
    <>
      <Formula caption="The smallest portfolio (least sum of squared weights) with exposure 1 to factor k and 0 to the rest.">
        min <T>w</T>w &nbsp; subject to &nbsp; Bw = e<sub>k</sub>
      </Formula>
      <Formula caption="Closed-form solution.">
        w = <T>B</T>(B<T>B</T>)<sup>−1</sup> e<sub>k</sub>
      </Formula>
      <Where
        items={[
          ["B", "factor loadings, one row per factor and one column per stock (step 4)"],
          [
            <>
              e<sub>k</sub>
            </>,
            "1 for the chosen factor k, 0 for every other factor",
          ],
        ]}
      />
      <Notice level="info" title="Correction to the guideline">
        The guideline prints the constraint <T>B</T>w = e<sub>k</sub> with the solution <T>B</T>(
        <T>B</T>B)<sup>−1</sup>e<sub>k</sub>, which mix two orientations of B, so the matrix sizes
        do not match. Writing B as factors × stocks, as the professor confirmed, the consistent pair
        is Bw = e<sub>k</sub> and w = <T>B</T>(B<T>B</T>)<sup>−1</sup>e<sub>k</sub>.
      </Notice>
    </>
  );
}

// ------------------------------------------------------------------ controls
function GmvpFacts({ result }: { result: Analysis }) {
  const m = result.gmvp.metrics;
  return (
    <>
      <p className={styles.controlLabel}>Nothing to choose</p>
      <p className={styles.muted}>
        The GMVP depends only on Σ: expected returns play no part, so it is the most stable of the
        three portfolios.
      </p>
      <dl className={`${styles.keyFigures} tabular`}>
        <div>
          <dt>Volatility</dt>
          <dd>{percent(m.volatility)}</dd>
        </div>
        <div>
          <dt>Short positions</dt>
          <dd>{m.shortPositions}</dd>
        </div>
        <div>
          <dt>Gross leverage</dt>
          <dd>{multiple(m.grossLeverage)}</dd>
        </div>
      </dl>
    </>
  );
}

const LAMBDA_MARKS = [1, 10, 100, 1000, 10000];

function RiskAversionControl({ result, selection, select }: MethodExplainerProps) {
  const points = result.meanVariance.points;
  const point = points[selection.lambdaIndex];
  const markIndex = (lam: number) =>
    points.reduce(
      (best, p, i) =>
        Math.abs(Math.log(p.riskAversion / lam)) <
        Math.abs(Math.log(points[best].riskAversion / lam))
          ? i
          : best,
      0,
    );

  return (
    <>
      <label htmlFor="lambda" className={styles.controlLabel}>
        <Term term="riskAversion">Risk aversion λ</Term>
      </label>
      <p className={`${styles.lambdaValue} tabular`}>λ = {riskAversion(point.riskAversion)}</p>
      <input
        id="lambda"
        className={styles.slider}
        type="range"
        min={0}
        max={points.length - 1}
        step={1}
        value={selection.lambdaIndex}
        aria-valuetext={`lambda ${riskAversion(point.riskAversion)}`}
        onChange={(event) => select({ lambdaIndex: Number(event.target.value) })}
      />
      <div className={styles.sliderScale}>
        {LAMBDA_MARKS.map((lam) => (
          <button
            key={lam}
            type="button"
            className={styles.lambdaMark}
            aria-label={`Set λ to ${riskAversion(lam)}`}
            onClick={() => select({ lambdaIndex: markIndex(lam) })}
          >
            {riskAversion(lam)}
          </button>
        ))}
      </div>
      <div className={styles.sliderScale}>
        <span>← Aggressive: more return, more risk</span>
        <span>Cautious: towards the GMVP →</span>
      </div>
      <dl className={`${styles.keyFigures} tabular`}>
        <div>
          <dt>
            <Term term="gamma">γ</Term>
          </dt>
          <dd>
            <Scientific value={point.gamma} />
          </dd>
        </div>
        <div>
          <dt>Gross leverage</dt>
          <dd>{multiple(point.metrics.grossLeverage)}</dd>
        </div>
        <div>
          <dt>Short positions</dt>
          <dd>{point.metrics.shortPositions}</dd>
        </div>
      </dl>
    </>
  );
}

function FactorControl({ result, selection, select }: MethodExplainerProps) {
  const portfolio = result.minNorm[selection.factorIndex];
  const description = result.factors.descriptions[selection.factorIndex];
  return (
    <>
      <p className={styles.controlLabel}>
        Target <Term term="factor">factor</Term> k
      </p>
      <SegmentedControl<number>
        label="Target factor"
        size="sm"
        value={selection.factorIndex}
        onChange={(factorIndex) => select({ factorIndex })}
        options={result.factors.names.map((name, k) => ({ value: k, label: name }))}
      />
      <p className={styles.muted}>{description}</p>
      <dl className={`${styles.keyFigures} tabular`}>
        <div>
          <dt>
            <Term term="netExposure">Net exposure</Term>
          </dt>
          <dd>{percent(portfolio.metrics.netExposure)}</dd>
        </div>
        <div>
          <dt>Sum of squared weights</dt>
          <dd>
            {decimal(
              portfolio.weights.reduce((s, w) => s + w * w, 0),
              3,
            )}
          </dd>
        </div>
      </dl>
      <p className={styles.muted}>
        There is no budget constraint, so the weights need not add up to 100%: this is a pure factor
        position, not a fully invested portfolio.
      </p>
    </>
  );
}
