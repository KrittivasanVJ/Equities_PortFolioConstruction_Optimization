/** Every ticker the interface starts with or suggests has a company name. */
import { describe, expect, it } from "vitest";
import { companyOf, QUICK_ADD } from "./companies";

const CONFIG = Object.values(
  import.meta.glob("../../../src/portfolio_lib/config.py", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
)[0] as string;

/** DEFAULT_TICKERS, read from the engine's own configuration. */
function defaultTickers(): string[] {
  const list = /DEFAULT_TICKERS: list\[str\] = \[([^\]]*)\]/.exec(CONFIG)?.[1] ?? "";
  return [...list.matchAll(/"([^"]+)"/g)].map((m) => m[1]);
}

describe("companies", () => {
  it("read the default tickers from the engine", () => {
    expect(defaultTickers()).toEqual(["AAPL", "MSFT", "JPM", "XOM", "JNJ", "PG", "KO", "NVDA"]);
  });

  it("name every default and Quick add ticker", () => {
    for (const ticker of [...defaultTickers(), ...QUICK_ADD]) {
      expect(companyOf(ticker)?.name, ticker).toBeTruthy();
    }
  });

  it("show nothing for an unknown ticker", () => {
    expect(companyOf("ZZZZ")).toBeNull();
    expect(companyOf("toString")).toBeNull();
  });
});
