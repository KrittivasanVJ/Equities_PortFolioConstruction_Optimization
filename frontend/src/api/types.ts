/**
 * Types of the API's JSON, mirroring backend/portfolio_api/schemas.py.
 *
 * Returns and risks are decimals (0.12 = 12%) and annualised unless a name says "daily".
 * Every list of numbers follows the order of `sample.tickers` (or of `factors.names`).
 */

export type Role = "analyst" | "reviewer" | "admin";
export type FactorModelId = "ff3" | "ff5";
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

export interface MinNormPortfolio extends Portfolio {
  factor: string;
  factorIndex: number;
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

export interface Analysis {
  runId: number | null;
  sample: {
    requested: string[];
    tickers: string[];
    dropped: string[];
    start: string;
    end: string;
    days: number;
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
    loadings: number[][];
    tStats: number[][];
    alpha: number[];
    rSquared: number[];
    days: number;
    start: string;
    end: string;
    dataEnd: string;
    riskFreeRate: number;
  };
  gmvp: Portfolio;
  meanVariance: MeanVariance;
  minNorm: MinNormPortfolio[];
  equalWeight: Portfolio;
  randomPortfolios: { volatility: number; expectedReturn: number }[];
}
