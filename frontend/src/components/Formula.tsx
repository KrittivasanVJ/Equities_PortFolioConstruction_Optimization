/**
 * Displayed formulas, written in the interface font so the page keeps a single typeface.
 *
 *   <Formula caption="…">w = <Frac num={…} den={…} /></Formula>
 *
 * Conventions: superscripts and subscripts use <sup>/<sub>; the vector of ones is a bold 1
 * (<One />), as in the notes, to tell it apart from the number 1.
 */
import type { ReactNode } from "react";
import { decimal } from "../lib/format";
import styles from "./Formula.module.css";

interface FormulaProps {
  children: ReactNode;
  /** A line under the formula, e.g. what it computes. */
  caption?: ReactNode;
}

export function Formula({ children, caption }: FormulaProps) {
  return (
    <figure className={styles.formula}>
      <div className={styles.math}>{children}</div>
      {caption && <figcaption className={styles.caption}>{caption}</figcaption>}
    </figure>
  );
}

/** A built-up fraction: numerator over denominator. */
export function Frac({ num, den }: { num: ReactNode; den: ReactNode }) {
  return (
    <span className={styles.frac}>
      <span className={styles.num}>{num}</span>
      <span className={styles.den}>{den}</span>
    </span>
  );
}

/** The vector of ones (bold), not the number 1. */
export function One() {
  return <b className={styles.one}>1</b>;
}

/** Σ⁻¹ */
export function SigmaInv() {
  return (
    <>
      Σ<sup>−1</sup>
    </>
  );
}

/** A transposed symbol, e.g. <T>w</T> for wᵀ. */
export function T({ children }: { children: ReactNode }) {
  return (
    <>
      {children}
      <sup>T</sup>
    </>
  );
}

/** A number in scientific notation with a real superscript, e.g. −1.95 × 10⁻⁵. */
export function Scientific({ value, digits = 2 }: { value: number; digits?: number }) {
  if (value === 0 || !Number.isFinite(value)) return <>{decimal(value, digits)}</>;
  let exponent = Math.floor(Math.log10(Math.abs(value)));
  let mantissa = value / 10 ** exponent;
  if (Math.abs(Number(mantissa.toFixed(digits))) >= 10) {
    exponent += 1; // 9.999 rounds up to 10.00: write it as 1.00 × 10^(e+1)
    mantissa /= 10;
  }
  return (
    <>
      {decimal(mantissa, digits)} × 10<sup>{exponent < 0 ? `−${-exponent}` : exponent}</sup>
    </>
  );
}

interface WhereProps {
  /** Symbol and its meaning, e.g. ["Σ", "covariance matrix of daily returns"]. */
  items: [ReactNode, ReactNode][];
}

/** The "where …" list that follows a formula. */
export function Where({ items }: WhereProps) {
  return (
    <dl className={styles.where}>
      {items.map(([symbol, meaning], index) => (
        <div key={index} className={styles.whereRow}>
          <dt>{symbol}</dt>
          <dd>{meaning}</dd>
        </div>
      ))}
    </dl>
  );
}
