/**
 * Number and date formatting, so every figure in the interface reads the same way.
 * Negative numbers use the typographic minus sign (−), not a hyphen.
 */

const MINUS = "−";

function fixed(value: number, digits: number): string {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Math.abs(value));
}

function sign(value: number, digits: number, alwaysSign: boolean): string {
  const rounded = Number(value.toFixed(digits));
  if (rounded < 0) return MINUS;
  return alwaysSign && rounded > 0 ? "+" : "";
}

/** 0.1213 → "12.1%" */
export function percent(value: number, digits = 1): string {
  return `${sign(value * 100, digits, false)}${fixed(value * 100, digits)}%`;
}

/** 0.0298 → "+3.0%",  −0.0319 → "−3.2%" */
export function signedPercent(value: number, digits = 1): string {
  return `${sign(value * 100, digits, true)}${fixed(value * 100, digits)}%`;
}

/** 0.9017 → "0.90" */
export function decimal(value: number, digits = 2): string {
  return `${sign(value, digits, false)}${fixed(value, digits)}`;
}

/** 1.25 → "+1.25" */
export function signedDecimal(value: number, digits = 2): string {
  return `${sign(value, digits, true)}${fixed(value, digits)}`;
}

/** 1.66 → "1.66×" */
export function multiple(value: number, digits = 2): string {
  return `${decimal(value, digits)}×`;
}

/** Money: 3.214 → "$3.21"; without cents, 32140.6 → "$32,141" */
export function dollars(value: number, cents = true): string {
  const digits = cents ? 2 : 0;
  return `${sign(value, digits, false)}$${fixed(value, digits)}`;
}

/** 1254 → "1,254" */
export function integer(value: number): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value);
}

/** A risk-aversion value: 10 → "10", 3.162 → "3.16", 1258.9 → "1,259" */
export function riskAversion(value: number): string {
  if (value >= 100) return integer(value);
  return new Intl.NumberFormat("en-US", { maximumSignificantDigits: 3 }).format(value);
}

/** "2021-01-05" → "5 Jan 2021" (dates are calendar days; no time zone shift). */
export function longDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

/** "2021-01-05" → "Jan 2021" */
export function monthYear(iso: string): string {
  const [year, month] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, 1)));
}
