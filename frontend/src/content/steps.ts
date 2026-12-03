/**
 * The guided workflow: six steps, each with a plain statement of what happens and why.
 */

export interface StepDefinition {
  number: number;
  title: string;
  /** A few words shown under the title in the step list. */
  hint: string;
  /** What the application does in this step. */
  what: string;
  /** Why the step matters for the result. */
  why: string;
  /** Steps 3–6 show results, so they open once an analysis has run. */
  needsResult: boolean;
}

export const STEPS: StepDefinition[] = [
  {
    number: 1,
    title: "Choose the stocks",
    hint: "What the portfolio may hold",
    what: "Pick the stocks the portfolio may hold. Type a ticker and press Enter to add it; select × to remove one.",
    why: "Every portfolio is a mix of exactly these stocks. Mixing stocks that do not move together is what lowers risk.",
    needsResult: false,
  },
  {
    number: 2,
    title: "Choose the period",
    hint: "History and factor model",
    what: "Pick the window of past prices to learn from and the factor model, then build the portfolios.",
    why: "Every estimate comes from this window. A longer window gives steadier estimates; a recent one reflects current conditions.",
    needsResult: false,
  },
  {
    number: 3,
    title: "Look at the data",
    hint: "Prices become returns",
    what: "We downloaded adjusted daily prices and turned them into daily returns, keeping only days on which every stock traded.",
    why: "The formulas use returns, not prices. This step shows exactly which data went in.",
    needsResult: true,
  },
  {
    number: 4,
    title: "Estimate the inputs",
    hint: "μ, Σ and factor loadings B",
    what: "From the daily returns we estimate each stock's expected return μ, how the stocks move together Σ, and each stock's exposure to the Fama-French factors B.",
    why: "These are the only inputs of the three formulas: the GMVP uses Σ, the mean-variance portfolio uses μ and Σ, and the Minimum-Norm portfolio uses B.",
    needsResult: true,
  },
  {
    number: 5,
    title: "Build the portfolio",
    hint: "Three methods, one formula each",
    what: "Choose a method. Each solves an optimisation problem exactly, in closed form, and returns one weight per stock.",
    why: "The methods answer different questions: the least risk, the best trade-off between return and risk, or a pure bet on one factor.",
    needsResult: true,
  },
  {
    number: 6,
    title: "Compare and verify",
    hint: "Side by side, with checks",
    what: "All three portfolios side by side, against the equal-weight benchmark and the efficient frontier, with every verification check.",
    why: "Seeing them together shows what each method gains and what it costs, and the checks prove each result satisfies its formula.",
    needsResult: true,
  },
];

export const STEP_COUNT = STEPS.length;
