/**
 * The verification checks of the selected portfolios, one property per phase:
 *   0 fully invested  ·  1 GMVP marginal risk  ·  2 Mean-Variance optimality  ·
 *   3 Minimum-Norm exposures  ·  4 Minimum-Norm is the smallest.
 *
 * Each measured error is placed on a scale from 1 down to 10⁻¹⁸: double precision carries about
 * 16 digits, so an error near 10⁻¹⁶ is zero up to rounding.
 */
import type { Check } from "../../api/types";
import { One, T } from "../../components/Formula";
import { decimal } from "../../lib/format";
import { Bars, Equation, Label, Passed, Scene, useEntered } from "../stage";
import type { AnimationProps } from "./types";
import styles from "./ChecksAnimation.module.css";

export function ChecksAnimation({ result, selection, phase }: AnimationProps) {
  const gmvp = result.gmvp.checks;
  const meanVariance = result.meanVariance.points[selection.lambdaIndex].checks;
  const k = Math.min(selection.factorIndex, result.minNorm.length - 1);
  const minNorm = result.minNorm[k];

  if (phase === 0) {
    return (
      <Scene>
        <Equation>
          <T>w</T>
          <One /> = 1
        </Equation>
        <Measured check={gmvp[0]} name="GMVP" error={Math.abs(firstNumber(gmvp[0].detail) - 1)} />
        <Measured
          check={meanVariance[0]}
          name="Mean-Variance"
          error={Math.abs(firstNumber(meanVariance[0].detail) - 1)}
        />
      </Scene>
    );
  }
  if (phase === 1) {
    return (
      <Scene>
        <Equation>(Σw)ᵢ is the same for every stock</Equation>
        <Measured check={gmvp[1]} name="GMVP" error={lastNumber(gmvp[1].detail)} />
      </Scene>
    );
  }
  if (phase === 2) {
    return (
      <Scene>
        <Equation>μ − λΣw = γ for every stock</Equation>
        <Measured
          check={meanVariance[1]}
          name="Mean-Variance"
          error={lastNumber(meanVariance[1].detail)}
        />
      </Scene>
    );
  }
  if (phase === 3) {
    return (
      <Scene>
        <Equation>
          Bw = e<sub>k</sub> &nbsp;(target {minNorm.factor})
        </Equation>
        <Label>Exposure to each factor</Label>
        <Bars
          rows={result.factors.names.map((name, i) => ({
            label: name,
            value: minNorm.exposures[i],
            tone: i === k ? ("accent" as const) : undefined,
          }))}
          format={(v) => decimal(v, 2)}
          domain={1}
        />
        <Measured
          check={minNorm.checks[1]}
          name="Minimum-Norm"
          error={lastNumber(minNorm.checks[1].detail)}
        />
      </Scene>
    );
  }
  return (
    <Scene>
      <Equation>Same weights from an independent solver (least squares)</Equation>
      <Measured
        check={minNorm.checks[2]}
        name="Minimum-Norm"
        error={lastNumber(minNorm.checks[2].detail)}
      />
    </Scene>
  );
}

/** One check: its measured error on a log scale, and the server's verdict. */
function Measured({ check, name, error }: { check: Check; name: string; error: number }) {
  const entered = useEntered();
  const exponent = Math.log10(Math.max(error, 1e-18)); // 0 … −18
  const position = entered ? Math.min(100, (-exponent / 18) * 100) : 0;
  return (
    <div className={styles.check}>
      <p className={styles.name}>
        {name}: {check.label}
      </p>
      <div className={styles.scale} aria-hidden="true">
        <span className={styles.precision} />
        <span className={styles.marker} style={{ left: `${position}%` }} />
      </div>
      <div className={styles.ticks} aria-hidden="true">
        <span>1</span>
        <span>10⁻⁶</span>
        <span>10⁻¹²</span>
        <span>10⁻¹⁸</span>
      </div>
      <p className={`${styles.detail} tabular`}>Measured: {check.detail}</p>
      {check.passed && <Passed>Passed: zero up to rounding</Passed>}
    </div>
  );
}

const NUMBER = /[-+]?\d*\.?\d+(?:e[-+]?\d+)?/gi;

function firstNumber(text: string): number {
  return Number(text.match(NUMBER)?.[0] ?? Number.NaN);
}

function lastNumber(text: string): number {
  const all = text.match(NUMBER) ?? [];
  return Math.abs(Number(all[all.length - 1] ?? Number.NaN));
}
