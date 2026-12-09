/**
 * The tickers the interface suggests (Quick add in step 1), and the company name and GICS
 * sector of every ticker it suggests or starts with. A ticker that is not listed here is shown
 * by its symbol alone.
 */

export const QUICK_ADD = [
  "GOOGL",
  "AMZN",
  "META",
  "TSLA",
  "BRK-B",
  "V",
  "WMT",
  "COST",
  "CVX",
  "PFE",
];

export interface Company {
  name: string;
  sector: string;
}

export const COMPANIES: Record<string, Company> = {
  // The default stocks
  AAPL: { name: "Apple Inc.", sector: "Information Technology" },
  MSFT: { name: "Microsoft Corporation", sector: "Information Technology" },
  JPM: { name: "JPMorgan Chase & Co.", sector: "Financials" },
  XOM: { name: "Exxon Mobil Corporation", sector: "Energy" },
  JNJ: { name: "Johnson & Johnson", sector: "Health Care" },
  PG: { name: "The Procter & Gamble Company", sector: "Consumer Staples" },
  KO: { name: "The Coca-Cola Company", sector: "Consumer Staples" },
  NVDA: { name: "NVIDIA Corporation", sector: "Information Technology" },
  // Quick add
  GOOGL: { name: "Alphabet Inc. (Class A)", sector: "Communication Services" },
  AMZN: { name: "Amazon.com, Inc.", sector: "Consumer Discretionary" },
  META: { name: "Meta Platforms, Inc.", sector: "Communication Services" },
  TSLA: { name: "Tesla, Inc.", sector: "Consumer Discretionary" },
  "BRK-B": { name: "Berkshire Hathaway Inc. (Class B)", sector: "Financials" },
  V: { name: "Visa Inc. (Class A)", sector: "Financials" },
  WMT: { name: "Walmart Inc.", sector: "Consumer Staples" },
  COST: { name: "Costco Wholesale Corporation", sector: "Consumer Staples" },
  CVX: { name: "Chevron Corporation", sector: "Energy" },
  PFE: { name: "Pfizer Inc.", sector: "Health Care" },
};

export function companyOf(ticker: string): Company | null {
  return Object.hasOwn(COMPANIES, ticker) ? COMPANIES[ticker] : null;
}
