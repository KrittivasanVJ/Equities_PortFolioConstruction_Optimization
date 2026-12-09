/**
 * The guided tours of the code windows: for each step of the analysis, the phases the
 * animation plays and the lines of server code each phase is about.
 *
 * A phase's `lines` name a function (as the API sends it) and a piece of text that appears on
 * exactly one line of it; that line is highlighted while the phase plays. The tests check every
 * piece of text against the real Python source, so a change to the code cannot silently break
 * a tour.
 */
import type { CodeTopic } from "../api/types";

export interface CodeLine {
  /** The function, e.g. "gmvp_solution" or "MeanVarianceFamily.weights". */
  block: string;
  /** Text found on exactly one line of that function. */
  text: string;
}

export interface TourPhase {
  title: string;
  /** What happens in this phase: one or two plain sentences. */
  text: string;
  lines: CodeLine[];
}

export interface CodeTour {
  /** The window's title. */
  title: string;
  /** One sentence under the title: what the code does. */
  summary: string;
  phases: TourPhase[];
}

const on = (block: string, ...texts: string[]): CodeLine[] =>
  texts.map((text) => ({ block, text }));

export const CODE_TOURS: Record<CodeTopic, CodeTour> = {
  pipeline: {
    title: "What happens when you build the portfolios",
    summary:
      "One request to the API runs the whole engine on the server and returns every number shown in this app.",
    phases: [
      {
        title: "Your request",
        text: "The browser sends your stocks, your dates and the factor model to the API running on AWS.",
        lines: on("run_analysis", "def run_analysis("),
      },
      {
        title: "1 · Data",
        text: "Adjusted closes come from the Postgres price cache (Yahoo Finance fills only what is missing) and become aligned daily returns.",
        lines: on("run_analysis", "sample = pl.fetch_returns("),
      },
      {
        title: "2 · Estimates",
        text: "μ and Σ are estimated from the returns; the factor loadings B from one regression per stock.",
        lines: on("run_analysis", "estimates = _estimate(sample"),
      },
      {
        title: "3 · Portfolios",
        text: "All three portfolios are solved in closed form, for every λ and every factor at once, each with the checks that verify it.",
        lines: on(
          "run_analysis",
          "gmvp = _gmvp(estimates",
          "mean_variance = _mean_variance(estimates)",
          "min_norm = _min_norm(estimates)",
        ),
      },
      {
        title: "4 · Response",
        text: "Everything returns in one response, so switching between portfolios never waits for the server again.",
        lines: on("run_analysis", "return AnalysisOut("),
      },
    ],
  },

  returns: {
    title: "From prices to daily returns",
    summary:
      "Adjusted close prices become one table of daily returns, on the days every stock traded.",
    phases: [
      {
        title: "Adjusted closes",
        text: "The window holds each stock's adjusted close (splits and dividends accounted for) on every trading day.",
        lines: on("_align_and_convert", "window = prices.reindex(columns=valid).loc[start:end]"),
      },
      {
        title: "One day's return",
        text: "A daily simple return is today's price divided by yesterday's, minus one.",
        lines: on("_align_and_convert", "returns = window.pct_change(fill_method=None).dropna()"),
      },
      {
        title: "Every day at once",
        text: "pct_change does the same division for every day and every stock in one step.",
        lines: on("_align_and_convert", "returns = window.pct_change(fill_method=None).dropna()"),
      },
      {
        title: "Aligned days only",
        text: "A day is kept only if every stock has a return, so all stocks are compared on exactly the same days.",
        lines: on("_align_and_convert", "returns = window.pct_change(fill_method=None).dropna()"),
      },
      {
        title: "Log returns for the factor model",
        text: "The factor regressions use log returns ln(1 + r), as the professor specified. For daily moves they are almost identical; μ and Σ keep the simple returns, which add up exactly across a portfolio.",
        lines: [],
      },
    ],
  },

  moments: {
    title: "Estimating μ and Σ",
    summary:
      "Two summaries of the daily returns feed every portfolio: the average return μ and the covariance matrix Σ.",
    phases: [
      {
        title: "The returns table",
        text: "T days by N stocks: one column of daily returns per stock.",
        lines: on("estimate_moments", "def estimate_moments("),
      },
      {
        title: "μ: average each column",
        text: "μ̂ᵢ is the average daily return of stock i over all T days.",
        lines: on("estimate_moments", "mu = returns.mean()"),
      },
      {
        title: "Σ: average co-movement",
        text: "Σ̂ᵢⱼ averages (rᵢ − μ̂ᵢ)(rⱼ − μ̂ⱼ) over the days: positive when the two stocks tend to move together.",
        lines: on("estimate_moments", "Sigma = returns.cov()"),
      },
      {
        title: "The whole matrix",
        text: "The diagonal holds each stock's variance and the matrix is symmetric. Any portfolio's variance is wᵀΣw.",
        lines: on("estimate_moments", "Sigma = returns.cov()"),
      },
    ],
  },

  factors: {
    title: "Estimating the factor loadings B",
    summary:
      "One least-squares regression per stock measures its exposure to each of the five Fama-French factors.",
    phases: [
      {
        title: "Log returns",
        text: "R = ln(1 + r): each stock's raw daily log return, as the professor specified. RF is not subtracted.",
        lines: [
          ...on("estimate_factor_loadings", "R = log_returns(stock_returns)"),
          ...on("log_returns", "return np.log1p(returns)"),
        ],
      },
      {
        title: "The five factors",
        text: "X has a column of ones for the intercept α, then one column per factor: Mkt-RF, SMB, HML, RMW and CMA.",
        lines: on("estimate_factor_loadings", "X = _design_matrix(explanatory)"),
      },
      {
        title: "Fit one line per stock",
        text: "Least squares finds the intercept and slopes that best explain the stock's log return. The line drawn is the market slope.",
        lines: [
          ...on("estimate_factor_loadings", "coef, residuals = _ols(X, Y)"),
          ...on("_ols", "np.linalg.lstsq(X, Y, rcond=None)"),
        ],
      },
      {
        title: "A column of B",
        text: "The slopes become the stock's column of B: its loading on each factor (B has one row per factor).",
        lines: on("estimate_factor_loadings", "B=coef[1:],"),
      },
      {
        title: "All of B",
        text: "Every stock is fitted at once, giving the K × N matrix B, factors × stocks, that the Minimum-Norm portfolio is built from.",
        lines: on("estimate_factor_loadings", "B=coef[1:],", "alpha=coef[0],"),
      },
    ],
  },

  gmvp: {
    title: "How the GMVP is computed",
    summary: "The lowest-risk fully invested portfolio, w = Σ⁻¹1 / 1ᵀΣ⁻¹1, in three lines of code.",
    phases: [
      {
        title: "The problem",
        text: "Minimise the variance wᵀΣw subject to investing all the money, wᵀ1 = 1. Σ is checked first: square, symmetric, invertible.",
        lines: on("gmvp_solution", 'S = _as_covariance(Sigma, "GMVP")'),
      },
      {
        title: "Solve Σx = 1",
        text: "One linear solve gives the raw weights x = Σ⁻¹1. No inverse matrix is ever formed.",
        lines: on("gmvp_solution", 'x = _solve(S, np.ones(S.shape[0]), "GMVP")'),
      },
      {
        title: "Add them up",
        text: "The raw weights sum to 1ᵀΣ⁻¹1.",
        lines: on("gmvp_solution", "total = float(x.sum())"),
      },
      {
        title: "Divide by the sum",
        text: "Dividing every raw weight by that sum makes the weights add up to exactly 1 and keeps their proportions.",
        lines: on("gmvp_solution", "weights=x / total"),
      },
      {
        title: "Why it is the minimum",
        text: "Every stock's risk contribution now equals its weight, and every stock adds the same marginal risk: no shift between stocks can lower the variance.",
        lines: [],
      },
    ],
  },

  "mean-variance": {
    title: "How the Mean-Variance portfolio is computed",
    summary: "w(λ) = (1/λ)Σ⁻¹(μ − γ1) for every risk aversion λ, from just two linear solves.",
    phases: [
      {
        title: "Two solves",
        text: "x = Σ⁻¹1 and y = Σ⁻¹μ are the only two linear systems the method needs.",
        lines: on(
          "mean_variance_family",
          'x = _solve(S, np.ones(S.shape[0]), "mean-variance portfolio")',
          'y = _solve(S, m, "mean-variance portfolio")',
        ),
      },
      {
        title: "Two numbers",
        text: "A = 1ᵀΣ⁻¹μ and C = 1ᵀΣ⁻¹1 summarise them. The budget multiplier is γ = (A − λ)/C.",
        lines: on("mean_variance_family", "A, B, C = float(y.sum()), float(m @ y), float(x.sum())"),
      },
      {
        title: "Two building blocks",
        text: "The GMVP x/C, and the tilt z = y − (A/C)x: a long-short mix whose weights sum to zero.",
        lines: on(
          "mean_variance_family",
          "return MeanVarianceFamily(w_gmvp=x / C, tilt=y - (A / C) * x",
        ),
      },
      {
        title: "Turn the dial λ",
        text: "w(λ) = w_GMVP + z/λ. A cautious investor (large λ) holds almost the GMVP; a bold one (small λ) adds much more tilt.",
        lines: on(
          "MeanVarianceFamily.weights",
          "return self.w_gmvp + self.tilt / _as_risk_aversion(lam)",
        ),
      },
      {
        title: "Your λ on the frontier",
        text: "Each λ gives one point on the efficient frontier, from the GMVP upwards. The point for your λ is marked.",
        lines: on(
          "MeanVarianceFamily.weights",
          "return self.w_gmvp + self.tilt / _as_risk_aversion(lam)",
        ),
      },
    ],
  },

  "min-norm": {
    title: "How the Minimum-Norm portfolio is computed",
    summary:
      "The smallest portfolio with exposure 1 to one factor and 0 to the others: w = Bᵀ(BBᵀ)⁻¹e_k.",
    phases: [
      {
        title: "The loadings B",
        text: "B is factors × stocks, as the professor writes it: row k holds every stock's loading on factor k (step 4).",
        lines: on("min_norm_solution", "B = _as_loadings(B)"),
      },
      {
        title: "BBᵀ",
        text: "BBᵀ is a small K × K matrix: how strongly the factor rows of B overlap across the stocks.",
        lines: on("min_norm_solution", "gram = B @ B.T"),
      },
      {
        title: "The target e_k",
        text: "Exposure 1 to the chosen factor and 0 to every other one.",
        lines: on("min_norm_solution", "e_k[k] = 1.0"),
      },
      {
        title: "Solve (BBᵀ)ν = e_k",
        text: "One K × K linear solve gives the multipliers ν, one per factor.",
        lines: on("min_norm_solution", "nu = _solve(gram, e_k"),
      },
      {
        title: "w = Bᵀν",
        text: "Each weight combines that stock's column of loadings with ν: the smallest portfolio (least Σw²) with exactly the target exposures.",
        lines: on("min_norm_solution", "weights=B.T @ nu"),
      },
      {
        title: "Check: Bw = e_k",
        text: "Multiplying back gives exposure 1 to the target factor and 0 to the others. The weights need not sum to 1.",
        lines: [],
      },
    ],
  },

  checks: {
    title: "How every result is verified",
    summary:
      "The server tests the defining property of each portfolio on the actual numbers before sending it.",
    phases: [
      {
        title: "Fully invested",
        text: "The weights of the GMVP and of every Mean-Variance portfolio must sum to 1.",
        lines: [
          ...on("_gmvp_checks", "_budget_check(w),"),
          ...on("_mean_variance_checks", "_budget_check(w),"),
        ],
      },
      {
        title: "GMVP: equal marginal risk",
        text: "At the minimum, adding a little of any stock raises the variance by the same amount: (Σw)ᵢ is equal for all i.",
        lines: on("_gmvp_checks", "marginal = Sigma @ w", "gap = float(np.ptp(marginal)"),
      },
      {
        title: "Mean-Variance: optimal",
        text: "The first-order condition: μ − λΣw must equal the same γ for every stock.",
        lines: on(
          "_mean_variance_checks",
          "deviation = float(np.abs(mu - risk_term - gamma).max())",
        ),
      },
      {
        title: "Minimum-Norm: exact exposures",
        text: "Bw must be 1 for the target factor and 0 for the others.",
        lines: on("_min_norm_checks", "exposures = B @ w"),
      },
      {
        title: "Minimum-Norm: the smallest",
        text: "An independent least-squares solver must find the same weights.",
        lines: on("_min_norm_checks", "reference, *_ = np.linalg.lstsq(B, target, rcond=None)"),
      },
    ],
  },
};
