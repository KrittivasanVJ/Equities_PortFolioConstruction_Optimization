/** Reading the analysis: which portfolio the current selection refers to, and how to name it. */
import type { Analysis, Method, Portfolio } from "../api/types";
import { riskAversion } from "../lib/format";
import type { Selection } from "./AnalysisContext";

export const METHODS: Record<Method, { name: string; short: string; question: string }> = {
  minNorm: {
    name: "Minimum-Norm",
    short: "A pure bet on one factor",
    question: "What is the smallest portfolio exposed to exactly one factor and to no other?",
  },
  gmvp: {
    name: "Global Minimum-Variance",
    short: "The lowest possible risk",
    question: "Of all fully invested portfolios, which one has the least risk?",
  },
  meanVariance: {
    name: "Mean-Variance Optimal",
    short: "Best return for your risk appetite",
    question:
      "Which portfolio gives the best trade-off between return and risk for my risk aversion λ?",
  },
};

export const METHOD_ORDER: Method[] = ["minNorm", "gmvp", "meanVariance"];

/** The portfolio the selection points at. */
export function selectedPortfolio(
  result: Analysis,
  selection: Selection,
  method = selection.method,
): Portfolio {
  switch (method) {
    case "minNorm":
      return result.minNorm[Math.min(selection.factorIndex, result.minNorm.length - 1)];
    case "gmvp":
      return result.gmvp;
    case "meanVariance":
      return result.meanVariance.points[selection.lambdaIndex];
  }
}

/** e.g. "Minimum-Norm (SMB)" or "Mean-Variance (λ = 10)". */
export function portfolioLabel(result: Analysis, selection: Selection, method: Method): string {
  if (method === "minNorm") return `Minimum-Norm (${result.factors.names[selection.factorIndex]})`;
  if (method === "meanVariance") {
    return `Mean-Variance (λ = ${riskAversion(result.meanVariance.points[selection.lambdaIndex].riskAversion)})`;
  }
  return "GMVP";
}
