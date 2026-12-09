/**
 * The project guideline (Final Project Guideline: Portfolio Construction), item by item, with
 * where the application meets each requirement. Shown in the "Guideline" window.
 */
import type { CodeTopic } from "../api/types";

export interface GuidelineItem {
  /** The requirement, as the guideline states it. */
  requirement: string;
  /** How and where the application meets it. */
  met: string;
  /** The step that shows it. */
  step: number;
  /** The code window that shows how it is computed, if any. */
  code?: CodeTopic;
}

export const GUIDELINE_TITLE = "Final Project Guideline: Portfolio Construction";

export const GUIDELINE: GuidelineItem[] = [
  {
    requirement: "Add or remove stocks from the current list using ticker symbols.",
    met: "Type a ticker and press Enter to add it; select × to remove one. The defaults can be restored at any time.",
    step: 1,
  },
  {
    requirement: "Choose a start date and an end date.",
    met: "Pick both dates, or a preset window; the factor model is chosen on the same step.",
    step: 2,
  },
  {
    requirement:
      "Switch between the three portfolios: Minimum-Norm, Global Minimum-Variance (GMVP) and Mean-Variance Optimal.",
    met: "One switch changes the portfolio instantly; step 6 compares all three side by side.",
    step: 5,
  },
  {
    requirement: "Minimum-Norm portfolio: minimise wᵀw subject to Bᵀw = e_k.",
    met: "Solved in closed form as w = Bᵀ(BBᵀ)⁻¹e_k with B written factors × stocks (so the constraint reads Bw = e_k), as the professor confirmed, for any of the five factors. B comes from regressing each stock's raw daily log returns on the five Fama-French factors with an intercept (step 4).",
    step: 5,
    code: "min-norm",
  },
  {
    requirement: "GMVP: minimise wᵀΣw subject to wᵀ1 = 1, with w = Σ⁻¹1 / 1ᵀΣ⁻¹1.",
    met: "Computed exactly by this formula, with one linear solve (no matrix inverse is formed).",
    step: 5,
    code: "gmvp",
  },
  {
    requirement:
      "Mean-Variance: maximise wᵀμ − (λ/2) wᵀΣw subject to wᵀ1 = 1, with w = (1/λ) Σ⁻¹(μ − γ1).",
    met: "Computed by this formula for every λ, with a slider to choose it.",
    step: 5,
    code: "mean-variance",
  },
  {
    requirement: "Calculate Σ upfront for the Minimum-Norm and GMVP portfolios.",
    met: "Σ is estimated in step 4, before any portfolio is built, and measures the risk wᵀΣw of every portfolio, Minimum-Norm included.",
    step: 4,
    code: "moments",
  },
  {
    requirement: "Generate different optimal portfolios for different values of λ, 0 < λ < ∞.",
    met: "81 Mean-Variance portfolios from λ = 1 to 10,000 are built at once; as λ → ∞ they approach the GMVP.",
    step: 5,
    code: "mean-variance",
  },
];

export const GUIDELINE_NOTE =
  "“1” in the formulas is the vector of ones. The factor model is FF5 only, as the professor asked. All figures are in-sample: estimated and evaluated on the same period.";
