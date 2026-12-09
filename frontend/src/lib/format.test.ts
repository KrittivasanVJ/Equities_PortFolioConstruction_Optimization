import { describe, expect, it } from "vitest";
import {
  decimal,
  dollars,
  integer,
  longDate,
  multiple,
  percent,
  riskAversion,
  signedPercent,
} from "./format";

describe("format", () => {
  it("writes percentages with a typographic minus sign", () => {
    expect(percent(0.1213)).toBe("12.1%");
    expect(percent(-0.0319)).toBe("−3.2%");
    expect(signedPercent(0.0298)).toBe("+3.0%");
    expect(signedPercent(-0.0319)).toBe("−3.2%");
  });

  it("never shows a sign on a value that rounds to zero", () => {
    expect(signedPercent(-0.00001)).toBe("0.0%");
    expect(decimal(-0.0001)).toBe("0.00");
  });

  it("formats multiples, integers and risk aversion values", () => {
    expect(multiple(1.6612)).toBe("1.66×");
    expect(integer(1254)).toBe("1,254");
    expect(riskAversion(10)).toBe("10");
    expect(riskAversion(3.1623)).toBe("3.16");
    expect(riskAversion(1258.9)).toBe("1,259");
  });

  it("formats calendar dates without a time-zone shift", () => {
    expect(longDate("2021-01-05")).toBe("5 Jan 2021");
    expect(longDate("2025-12-31")).toBe("31 Dec 2025");
  });
});

describe("dollars", () => {
  it("shows cents by default and whole dollars on request", () => {
    expect(dollars(3.214)).toBe("$3.21");
    expect(dollars(10.71)).toBe("$10.71");
    expect(dollars(32140.6, false)).toBe("$32,141");
    expect(dollars(10000, false)).toBe("$10,000");
    expect(dollars(1, false)).toBe("$1");
  });

  it("puts the minus sign before the dollar sign", () => {
    expect(dollars(-2.5)).toBe("−$2.50");
  });
});
