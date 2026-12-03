"""Risk and performance measures of a portfolio, in-sample.

Inputs are DAILY; the returned figures are annualised where the name says so.

    expected return      wᵀμ × 252
    volatility           √(wᵀΣw × 252)
    Sharpe ratio         (wᵀμ − RF·1ᵀw) / √(wᵀΣw) × √252
    Value-at-Risk        VaR_α = F_L⁻¹(α), the α-quantile of the daily loss L = −wᵀr_t
    Expected Shortfall   ES_α = E[L | L ≥ VaR_α], the average loss in the worst (1−α) of days
    (VaR and ES follow the definitions of Lecture 1, "Risk Metrics".)

In the Sharpe ratio, RF·1ᵀw is the cost of financing the money invested: it equals the usual RF
for a fully invested portfolio (1ᵀw = 1) and handles the Minimum-Norm portfolio, which need not
be fully invested.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import TRADING_DAYS, VAR_CONFIDENCE


@dataclass(frozen=True)
class PortfolioMetrics:
    """In-sample summary of one portfolio.

    Attributes:
        expected_return: annualised mean return.
        volatility: annualised standard deviation of returns.
        sharpe_ratio: annualised return per unit of risk, above the risk-free rate.
        value_at_risk: 1-day historical VaR at ``confidence``, as a positive fraction of capital.
        expected_shortfall: 1-day historical ES at ``confidence``, as a positive fraction.
        max_drawdown: largest peak-to-trough fall of the growth path, as a positive fraction.
        gross_leverage: Σ|w_i| (1 for a portfolio without short positions).
        net_exposure: Σ w_i (1 for a fully invested portfolio).
        short_positions: number of stocks with a negative weight.
        confidence: the VaR/ES confidence level, e.g. 0.95.
    """

    expected_return: float
    volatility: float
    sharpe_ratio: float
    value_at_risk: float
    expected_shortfall: float
    max_drawdown: float
    gross_leverage: float
    net_exposure: float
    short_positions: int
    confidence: float


def portfolio_daily_returns(weights: np.ndarray, returns: pd.DataFrame) -> pd.Series:
    """The portfolio's daily return series  p_t = wᵀr_t  (simple returns aggregate linearly)."""
    return pd.Series(returns.to_numpy() @ np.asarray(weights, dtype=float), index=returns.index)


def historical_var_es(
    daily: pd.Series | np.ndarray, confidence: float = VAR_CONFIDENCE
) -> tuple[float, float]:
    """Historical Value-at-Risk and Expected Shortfall of daily returns, as positive losses."""
    losses = -np.asarray(daily, dtype=float)
    var = float(np.quantile(losses, confidence))
    es = float(losses[losses >= var].mean())
    return var, es


def max_drawdown(daily: pd.Series | np.ndarray) -> float:
    """Largest peak-to-trough fall of the path of $1 grown at the daily returns."""
    growth = np.cumprod(1.0 + np.asarray(daily, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[1.0], growth]))[1:]  # the start counts as a peak
    return float(np.clip(1.0 - growth / peak, 0.0, 1.0).max())


def risk_contributions(weights: np.ndarray, Sigma: np.ndarray) -> np.ndarray:
    """Each stock's share of portfolio variance:  RC_i = w_i·(Σw)_i / (wᵀΣw);  Σ RC_i = 1."""
    w = np.asarray(weights, dtype=float)
    marginal = Sigma @ w
    return w * marginal / float(w @ marginal)


def portfolio_metrics(
    weights: np.ndarray,
    returns: pd.DataFrame,
    mu: np.ndarray,
    Sigma: np.ndarray,
    rf_daily: float = 0.0,
    confidence: float = VAR_CONFIDENCE,
) -> PortfolioMetrics:
    """All in-sample measures of one portfolio (see the module docstring for the formulas)."""
    w = np.asarray(weights, dtype=float)
    mean_daily = float(w @ mu)
    sd_daily = float(np.sqrt(max(float(w @ Sigma @ w), 0.0)))
    daily = portfolio_daily_returns(w, returns)
    var, es = historical_var_es(daily, confidence)
    sharpe = (mean_daily - rf_daily * float(w.sum())) / sd_daily * np.sqrt(TRADING_DAYS)
    return PortfolioMetrics(
        expected_return=mean_daily * TRADING_DAYS,
        volatility=sd_daily * np.sqrt(TRADING_DAYS),
        sharpe_ratio=float(sharpe) if sd_daily > 0 else float("nan"),
        value_at_risk=var,
        expected_shortfall=es,
        max_drawdown=max_drawdown(daily),
        gross_leverage=float(np.abs(w).sum()),
        net_exposure=float(w.sum()),
        short_positions=int((w < 0).sum()),
        confidence=confidence,
    )
