/**
 * Made-up candlestick data for the sign-in page's background: a random walk whose volatility
 * drifts slowly, so calm and busy stretches alternate like a real market. Seeded, so every
 * visit shows the same calm picture. Not market data, and never used in any calculation.
 */

export interface Candle {
  open: number;
  high: number;
  low: number;
  close: number;
}

/** A small, fast, seeded random number generator in [0, 1) (mulberry32). */
export function seededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** A standard normal draw (Box–Muller). */
function normal(random: () => number): number {
  const u = Math.max(random(), 1e-12);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * random());
}

const TYPICAL_VOLATILITY = 0.012; // per candle

/** An endless stream of candles: each opens at the previous close. */
export function candleStream(seed: number, start = 100): () => Candle {
  const random = seededRandom(seed);
  let price = start;
  let volatility = TYPICAL_VOLATILITY;
  return () => {
    // Volatility reverts slowly towards its typical level, with small random shocks.
    volatility = 0.92 * volatility + 0.08 * TYPICAL_VOLATILITY + 0.0015 * normal(random);
    volatility = Math.min(0.03, Math.max(0.004, volatility));
    const open = price;
    const close = open * Math.exp(0.0002 + volatility * normal(random));
    const high = Math.max(open, close) * (1 + 0.5 * volatility * Math.abs(normal(random)));
    const low = Math.min(open, close) * (1 - 0.5 * volatility * Math.abs(normal(random)));
    price = close;
    return { open, high, low, close };
  };
}

/** The simple moving average of `values` over `window` points (shorter at the start). */
export function movingAverage(values: number[], window: number): number[] {
  let sum = 0;
  return values.map((value, i) => {
    sum += value;
    if (i >= window) sum -= values[i - window];
    return sum / Math.min(i + 1, window);
  });
}
