import { describe, expect, it } from "vitest";
import { extent, linearScale, niceDomain, niceTicks } from "./scale";

describe("scale", () => {
  it("maps a domain linearly onto pixels", () => {
    const x = linearScale([0, 1], [100, 300]);
    expect(x(0)).toBe(100);
    expect(x(0.5)).toBe(200);
    expect(x(1)).toBe(300);
  });

  it("chooses round tick steps of 1, 2 or 5 × 10ⁿ", () => {
    expect(niceTicks(0, 1, 5)).toEqual([0, 0.2, 0.4, 0.6, 0.8, 1]);
    // A range of 0.65 in about five steps: 0.2 is the round step (0.1 would give seven ticks).
    expect(niceTicks(-0.2, 0.45, 5)).toEqual([-0.2, 0, 0.2, 0.4]);
    expect(niceTicks(0, 0.55, 6)).toEqual([0, 0.1, 0.2, 0.3, 0.4, 0.5]);
  });

  it("extends a domain to the surrounding ticks", () => {
    expect(niceDomain(-0.13, 0.34, 5)).toEqual([-0.2, 0.4]);
  });

  it("finds the extent of a list", () => {
    expect(extent([3, -1, 2])).toEqual([-1, 3]);
  });
});
