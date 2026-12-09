import { describe, expect, it } from "vitest";
import { candleStream, movingAverage, seededRandom } from "./candles";

describe("candleStream", () => {
  it("produces valid candles that chain together", () => {
    const next = candleStream(1);
    let previous = next();
    for (let i = 0; i < 2000; i++) {
      const candle = next();
      expect(candle.open).toBeCloseTo(previous.close, 12);
      expect(candle.high).toBeGreaterThanOrEqual(Math.max(candle.open, candle.close));
      expect(candle.low).toBeLessThanOrEqual(Math.min(candle.open, candle.close));
      expect(candle.low).toBeGreaterThan(0);
      previous = candle;
    }
  });

  it("is reproducible for a seed", () => {
    const a = candleStream(42);
    const b = candleStream(42);
    for (let i = 0; i < 50; i++) expect(a()).toEqual(b());
  });
});

describe("seededRandom", () => {
  it("stays in [0, 1)", () => {
    const random = seededRandom(7);
    for (let i = 0; i < 10000; i++) {
      const x = random();
      expect(x).toBeGreaterThanOrEqual(0);
      expect(x).toBeLessThan(1);
    }
  });
});

describe("movingAverage", () => {
  it("averages the last `window` values", () => {
    expect(movingAverage([1, 2, 3, 4, 5], 2)).toEqual([1, 1.5, 2.5, 3.5, 4.5]);
  });
});
