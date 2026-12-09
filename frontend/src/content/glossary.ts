/**
 * Every term the interface explains, in one place.
 *
 * Each entry is shown in a hover/focus help window wherever the term appears. Keep each body
 * to two or three plain sentences: what it is, and why it matters here.
 */

export interface GlossaryEntry {
  title: string;
  body: string;
}

export const GLOSSARY = {
  // ------------------------------------------------------------------ data
  ticker: {
    title: "Ticker",
    body: "The short code a stock trades under, for example AAPL for Apple or JPM for JPMorgan Chase.",
  },
  adjustedClose: {
    title: "Adjusted close price",
    body: "The closing price corrected for dividends and stock splits. Without the correction, a split would look like a crash.",
  },
  dailyReturn: {
    title: "Daily return",
    body: "The percentage change in price from one trading day to the next: today's price divided by yesterday's, minus 1.",
  },
  growthOfOne: {
    title: "Growth of $1",
    body: "What $1 (or the amount you choose) invested at the close of the first day would be worth on each later day, with dividends reinvested.",
  },
  tradingDays: {
    title: "Trading days",
    body: "Days on which every chosen stock has a price. Days on which any stock is missing are left out, so every stock is measured over the same days.",
  },

  // ------------------------------------------------------------------ estimates
  expectedReturn: {
    title: "Expected return (μ)",
    body: "The average daily return over the period, shown per year (× 252 trading days). It is a measurement of the past, not a forecast.",
  },
  volatility: {
    title: "Volatility (σ)",
    body: "The standard deviation of returns: how much the value typically swings. Shown per year (× √252). Higher volatility means more risk.",
  },
  returnPerRisk: {
    title: "Return per unit of risk",
    body: "Expected return divided by volatility. It compares stocks that have very different levels of risk.",
  },
  covariance: {
    title: "Covariance matrix (Σ)",
    body: "A table of how every pair of stocks moves together; its diagonal holds each stock's variance. The GMVP and the mean-variance portfolio are both built from it.",
  },
  correlation: {
    title: "Correlation",
    body: "Covariance rescaled to lie between −1 and 1. Near 1, two stocks move together. Near 0, they are unrelated. Combining stocks with low correlation is what lowers risk.",
  },
  conditionNumber: {
    title: "Condition number of Σ",
    body: "Largest divided by smallest eigenvalue of Σ. The larger it is, the more small errors in the data move the weights. Below about ten billion the calculation is numerically safe.",
  },
  factor: {
    title: "Factor",
    body: "A broad source of return that many stocks share. Fama and French measure each factor as the return of a long/short portfolio, such as small minus big companies.",
  },
  factorLoading: {
    title: "Factor loading",
    body: "How strongly a stock reacts to a factor. A market loading of 1.5 means the stock tends to move 1.5% when the market moves 1%. Found by regressing the stock's daily log return, ln(1 + r), on the five Fama-French factors with an intercept, as the professor specified.",
  },
  tStat: {
    title: "t-statistic",
    body: "How far an estimate is from zero, in standard errors. Beyond about ±2 the loading is very unlikely to be zero by chance. Uses heteroskedasticity-robust (White) standard errors.",
  },
  rSquared: {
    title: "R²",
    body: "The share of a stock's daily ups and downs that the factors explain, from 0% to 100%.",
  },
  riskFree: {
    title: "Risk-free rate",
    body: "The return on one-month US Treasury bills, taken from the Fama-French data. Used for the Sharpe ratio; it is not subtracted in the factor regressions.",
  },

  // ------------------------------------------------------------------ portfolios
  weight: {
    title: "Weight",
    body: "The share of the money placed in a stock. A weight of 25% means $25 of every $100.",
  },
  shortPosition: {
    title: "Short position",
    body: "A negative weight: the stock is borrowed and sold, so the portfolio gains when its price falls. Short positions are allowed here, as in the project guideline.",
  },
  fullyInvested: {
    title: "Fully invested",
    body: "The weights add up to 100%: all the money is invested. Money raised by short sales pays for extra long positions.",
  },
  gmvp: {
    title: "Global Minimum-Variance Portfolio",
    body: "Of all fully invested portfolios of these stocks, the one with the lowest variance. It uses only Σ and ignores expected returns.",
  },
  meanVariance: {
    title: "Mean-Variance Optimal Portfolio",
    body: "The portfolio with the best trade-off between expected return and risk, for a chosen risk aversion λ.",
  },
  minNorm: {
    title: "Minimum-Norm Portfolio",
    body: "The smallest portfolio (lowest sum of squared weights) with exposure exactly 1 to one chosen factor and exactly 0 to every other factor: a pure bet on that factor.",
  },
  riskAversion: {
    title: "Risk aversion (λ)",
    body: "How strongly risk is penalised. A small λ accepts large risks for higher expected return; a very large λ gives the minimum-variance portfolio.",
  },
  gamma: {
    title: "Budget multiplier (γ)",
    body: "The Lagrange multiplier of the budget constraint. It is the value that makes the weights add up to exactly 100%: γ = (A − λ) / C.",
  },
  tilt: {
    title: "Tilt (z)",
    body: "A long/short portfolio whose weights add up to zero. Every mean-variance portfolio is the GMVP plus this tilt divided by λ.",
  },
  efficientFrontier: {
    title: "Efficient frontier",
    body: "The highest expected return available at each level of risk with these stocks. No fully invested portfolio lies above or to the left of it.",
  },
  factorExposure: {
    title: "Factor exposure",
    body: "The portfolio's loading on each factor: the weighted sum of its stocks' loadings.",
  },
  riskContribution: {
    title: "Risk contribution",
    body: "Each stock's share of the portfolio's variance. The shares add up to 100%; a stock can hold little money but contribute much risk.",
  },
  equalWeight: {
    title: "Equal-weight benchmark",
    body: "The same amount in every stock (1/N each). A simple reference point that needs no estimation.",
  },

  // ------------------------------------------------------------------ metrics
  sharpe: {
    title: "Sharpe ratio",
    body: "Return above the risk-free rate per unit of volatility, per year. Higher is better: more reward for each unit of risk taken.",
  },
  valueAtRisk: {
    title: "Value-at-Risk (95%, 1 day)",
    body: "On 95% of days the loss was smaller than this; on the worst 5% it was larger. Measured from the portfolio's actual daily returns in the period.",
  },
  expectedShortfall: {
    title: "Expected shortfall (95%, 1 day)",
    body: "The average loss on the worst 5% of days: how bad the bad days were, once they happened.",
  },
  maxDrawdown: {
    title: "Maximum drawdown",
    body: "The largest fall from a peak to a later low over the period.",
  },
  grossLeverage: {
    title: "Gross leverage",
    body: "The sum of the absolute weights. 1.00× means no short positions; 2.00× means $200 of long and short positions per $100.",
  },
  netExposure: {
    title: "Net exposure",
    body: "The sum of the weights. 100% for a fully invested portfolio; it can differ for the Minimum-Norm portfolio, which has no budget constraint.",
  },
  inSample: {
    title: "In-sample",
    body: "Measured on the same period the weights were estimated from, so the figures describe the past and are optimistic about the future.",
  },
} satisfies Record<string, GlossaryEntry>;

export type GlossaryKey = keyof typeof GLOSSARY;
