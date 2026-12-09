/**
 * Building blocks of the code-window animations: bars, matrices, equations and timing hooks.
 *
 * Movement comes from CSS transitions: a scene renders the state of the current phase, and
 * when the phase changes the same elements glide to their new sizes and colours. The colours
 * follow the interface's rules: blue for positive values, red for negative ones, the accent
 * for "this is what the code is working on", green only for a passed check.
 */
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import styles from "./stage.module.css";

// ------------------------------------------------------------------ timing
/** False on the first frame, true from the next: lets elements grow in from zero. */
export function useEntered(): boolean {
  const [entered, setEntered] = useState(false);
  useEffect(() => {
    const frame = requestAnimationFrame(() => setEntered(true));
    return () => cancelAnimationFrame(frame);
  }, []);
  return entered;
}

/** Counts 0, 1, … up to `count − 1`, one step every `interval` ms (stays at 0 when idle). */
export function useStepper(count: number, interval: number, active = true): number {
  const [step, setStep] = useState(0);
  useEffect(() => {
    if (!active) {
      setStep(0);
      return;
    }
    const timer = window.setInterval(
      () => setStep((current) => (current < count - 1 ? current + 1 : current)),
      interval,
    );
    return () => window.clearInterval(timer);
  }, [count, interval, active]);
  return step;
}

/** A number that runs from 0 to `target` over `duration` ms, easing out. */
export function useCountUp(target: number, duration = 900): number {
  const [value, setValue] = useState(0);
  useEffect(() => {
    let frame = 0;
    const started = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - started) / duration);
      setValue(target * (1 - (1 - t) ** 3));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target, duration]);
  return value;
}

// ------------------------------------------------------------------ layout
/** One phase of an animation: a vertical stack, centred in the stage. */
export function Scene({ children }: { children: ReactNode }) {
  return <div className={styles.scene}>{children}</div>;
}

/** Two blocks side by side (stacked on narrow screens). */
export function Columns({ children }: { children: ReactNode }) {
  return <div className={styles.columns}>{children}</div>;
}

/** A displayed equation line (same typeface as the rest of the interface). */
export function Equation({ children, muted }: { children: ReactNode; muted?: boolean }) {
  return <p className={muted ? styles.equationMuted : styles.equation}>{children}</p>;
}

/** A small label above a block, e.g. "x = Σ⁻¹1 (one number per stock)". */
export function Label({ children }: { children: ReactNode }) {
  return <p className={styles.label}>{children}</p>;
}

/** A value the code computed, shown prominently, e.g. 1ᵀΣ⁻¹1 = 12,345. */
export function Readout({ name, value }: { name: ReactNode; value: ReactNode }) {
  return (
    <p className={styles.readout}>
      <span className={styles.readoutName}>{name}</span>
      <span className={`${styles.readoutValue} tabular`}>{value}</span>
    </p>
  );
}

// ------------------------------------------------------------------ bars
export interface BarRow {
  /** Unique key when two rows share a label (defaults to the label). */
  id?: string;
  label: string;
  value: number;
  /** accent: the row the code is working on · muted: not part of this step. */
  tone?: "accent" | "muted";
}

/** weights: blue for long, red for short · returns: green for a gain, red for a loss. */
export type Palette = "weights" | "returns";

interface BarsProps {
  rows: BarRow[];
  format: (value: number) => string;
  palette?: Palette;
  /** The absolute value that fills half the track; defaults to the largest |value|. */
  domain?: number;
  /** Delay between successive rows when they first appear (ms). */
  stagger?: number;
}

/** Horizontal bars around a zero line: positive values grow right in blue, negative left in red. */
export function Bars({ rows, format, domain, stagger = 0, palette = "weights" }: BarsProps) {
  const entered = useEntered();
  const scale = domain ?? Math.max(1e-12, ...rows.map((r) => Math.abs(r.value)));
  return (
    <div className={styles.bars}>
      {rows.map((row, i) => {
        const share = entered ? Math.min(1, Math.abs(row.value) / scale) * 50 : 0;
        const style: CSSProperties = {
          left: `${row.value < 0 ? 50 - share : 50}%`,
          width: `${share}%`,
          transitionDelay: entered ? `${i * stagger}ms` : undefined,
        };
        const sign =
          palette === "returns"
            ? row.value < 0
              ? styles.loss
              : styles.gain
            : row.value < 0
              ? styles.negative
              : styles.positive;
        return (
          <div
            key={row.id ?? row.label}
            className={row.tone === "muted" ? styles.barRowMuted : styles.barRow}
          >
            <span className={row.tone === "accent" ? styles.barLabelAccent : styles.barLabel}>
              {row.label}
            </span>
            <span className={styles.track}>
              <span className={styles.zero} />
              <span className={`${styles.bar} ${sign}`} style={style} />
            </span>
            <span className={`${styles.barValue} tabular`}>{format(row.value)}</span>
          </div>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------ matrices
interface MatrixProps {
  rowLabels: string[];
  colLabels: string[];
  values: number[][];
  format: (value: number) => string;
  /** The cells the current phase is about. */
  highlight?: (row: number, col: number) => boolean;
  /** Hide the numbers (for large matrices): the shading still shows the pattern. */
  showValues?: boolean;
  /** Delay between successive cells when they first appear (ms). */
  stagger?: number;
  palette?: Palette;
}

/** A labelled matrix whose cells are shaded by sign and size. */
export function Matrix({
  rowLabels,
  colLabels,
  values,
  format,
  highlight,
  showValues = true,
  stagger = 0,
  palette = "weights",
}: MatrixProps) {
  const entered = useEntered();
  const largest = Math.max(1e-12, ...values.flat().map(Math.abs));
  const columns = colLabels.length;
  return (
    <div
      className={styles.matrix}
      style={{ gridTemplateColumns: `auto repeat(${columns}, minmax(0, 1fr))` }}
    >
      <span />
      {colLabels.map((label) => (
        <span key={`column-${label}`} className={styles.matrixHead}>
          {label}
        </span>
      ))}
      {values.flatMap((row, r) => [
        <span key={`row-${r}`} className={styles.matrixHead}>
          {rowLabels[r]}
        </span>,
        ...row.map((value, c) => (
          <span
            key={`${r}-${c}`}
            className={highlight?.(r, c) ? styles.cellLit : styles.cell}
            style={cellStyle(value, largest, entered, (r * columns + c) * stagger, palette)}
          >
            {showValues ? format(value) : ""}
          </span>
        )),
      ])}
    </div>
  );
}

/** Shaded by sign (palette colours) and size; light text on strongly coloured cells. */
function cellStyle(
  value: number,
  largest: number,
  entered: boolean,
  delay: number,
  palette: Palette,
): CSSProperties {
  const strength = Math.min(1, Math.abs(value) / largest);
  const colour =
    palette === "returns"
      ? value < 0
        ? "var(--color-loss-fill)"
        : "var(--color-gain-fill)"
      : value < 0
        ? "var(--color-negative)"
        : "var(--color-positive)";
  return {
    background: entered
      ? `color-mix(in srgb, ${colour} ${Math.round(8 + 62 * strength)}%, var(--color-surface))`
      : "var(--color-surface)",
    color: strength > 0.62 ? "var(--color-surface)" : undefined,
    transitionDelay: entered && delay ? `${delay}ms` : undefined,
  };
}

// ------------------------------------------------------------------ status
/** A green tick with a label: only for something that has been verified. */
export function Passed({ children }: { children: ReactNode }) {
  return (
    <p className={styles.passed}>
      <span className={styles.tick} aria-hidden="true">
        ✓
      </span>
      {children}
    </p>
  );
}
