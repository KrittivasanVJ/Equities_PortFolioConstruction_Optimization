/**
 * Types of the API's JSON, mirroring backend/portfolio_api/schemas.py.
 *
 * Returns and risks are decimals (0.12 = 12%) and annualised unless a name says "daily".
 * Every list of numbers follows the order of `sample.tickers` (or of `factors.names`).
 */

export type Role = "analyst" | "reviewer" | "admin";
/** FF5 only, as the professor asked. */
export type FactorModelId = "ff5";
export type Method = "minNorm" | "gmvp" | "meanVariance";

// ------------------------------------------------------------------ authentication
export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
}

export interface Session {
  accessToken: string;
  expiresAt: string;
  user: User;
}

// ------------------------------------------------------------------ reference data
export interface FactorInfo {
  id: string;
  description: string;
}

export interface FactorModel {
  id: FactorModelId;
  name: string;
  factors: FactorInfo[];
  dataStart: string;
  dataEnd: string;
}

export interface Meta {
  defaultTickers: string[];
  defaultStart: string;
  defaultEnd: string;
  defaultRiskAversion: number;
  defaultFactorModel: FactorModelId;
  factorModels: FactorModel[];
  limits: { minTickers: number; maxTickers: number; minTradingDays: number };
  tradingDaysPerYear: number;
  varConfidence: number;
}

// ------------------------------------------------------------------ analysis
export interface AnalysisRequest {
  tickers: string[];
  start: string;
  end: string;
  factorModel: FactorModelId;
}

export interface Notice {
  code: string;
  message: string;
  level: "info" | "warning";
}

export interface Check {
  label: string;
  detail: string;
  passed: boolean;
}

export interface Metrics {
  expectedReturn: number;
  volatility: number;
  sharpeRatio: number | null;
  valueAtRisk: number;
  expectedShortfall: number;
  maxDrawdown: number;
  grossLeverage: number;
  netExposure: number;
  shortPositions: number;
  confidence: number;
}

export interface Portfolio {
  weights: number[];
  metrics: Metrics;
  exposures: number[];
  riskContributions: number[];
  checks: Check[];
}

export interface GmvpPortfolio extends Portfolio {
  /** x = Σ⁻¹1, the solution of Σx = 1. */
  rawWeights: number[];
  /** 1ᵀΣ⁻¹1; the weights are x / total. */
  total: number;
}

export interface MinNormPortfolio extends Portfolio {
  factor: string;
  factorIndex: number;
  /** BBᵀ (K × K). */
  gram: number[][];
  /** ν = (BBᵀ)⁻¹e_k; the weights are Bᵀν. */
  multipliers: number[];
}

export interface MeanVariancePoint extends Portfolio {
  riskAversion: number;
  gamma: number;
}

export interface MeanVariance {
  points: MeanVariancePoint[];
  defaultIndex: number;
  tilt: number[];
  A: number;
  C: number;
}

export interface Asset {
  ticker: string;
  expectedReturn: number;
  volatility: number;
  returnPerRisk: number;
  maxDrawdown: number;
}

/** The first trading days of the sample: how prices become returns. */
export interface Preview {
  /** The day before the first return, then one date per return. */
  dates: string[];
  prices: Record<string, number[]>;
  /** r_t = P_t / P_{t−1} − 1 (one fewer than prices). */
  returns: Record<string, number[]>;
  /** ln(1 + r_t), used by the factor regressions. */
  logReturns: Record<string, number[]>;
}

/** Evenly spaced days of the regression data, daily decimals. */
export interface RegressionSample {
  dates: string[];
  factors: Record<string, number[]>;
  /** Daily log returns R = ln(1 + r) (RF is not subtracted). */
  logReturns: Record<string, number[]>;
}

export interface Analysis {
  runId: number | null;
  sample: {
    requested: string[];
    tickers: string[];
    dropped: string[];
    start: string;
    end: string;
    days: number;
    preview: Preview;
  };
  notices: Notice[];
  assets: Asset[];
  growth: { dates: string[]; series: Record<string, number[]> };
  estimates: {
    meanDaily: number[];
    covarianceDaily: number[][];
    correlation: number[][];
    conditionNumber: number;
    minEigenvalue: number;
  };
  factors: {
    model: FactorModelId;
    modelName: string;
    names: string[];
    descriptions: string[];
    /** B, K × N: row k = factor k, column i = stock i (as the professor writes it). */
    loadings: number[][];
    /** Robust t-statistics of B, K × N. */
    tStats: number[][];
    alpha: number[];
    rSquared: number[];
    days: number;
    start: string;
    end: string;
    dataEnd: string;
    riskFreeRate: number;
    regression: RegressionSample;
  };
  gmvp: GmvpPortfolio;
  meanVariance: MeanVariance;
  minNorm: MinNormPortfolio[];
  equalWeight: Portfolio;
  randomPortfolios: { volatility: number; expectedReturn: number }[];
}

// ------------------------------------------------------------------ source code
export type CodeTopic =
  "pipeline" | "returns" | "moments" | "factors" | "gmvp" | "mean-variance" | "min-norm" | "checks";

export interface CodeBlock {
  /** e.g. "gmvp_solution" or "MeanVarianceFamily.weights". */
  name: string;
  /** e.g. "src/portfolio_lib/portfolios.py". */
  file: string;
  /** Line number of the block's first line in that file. */
  startLine: number;
  source: string;
}

export interface SourceCode {
  topic: string;
  blocks: CodeBlock[];
}
