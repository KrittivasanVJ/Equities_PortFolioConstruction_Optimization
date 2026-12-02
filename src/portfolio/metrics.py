"""Portfolio statistics and capital allocation.

``annualised_stats`` is notebook 02's B2 helper and ``risk_contributions`` notebook 02's A11 helper, with the
inputs (mu, Sigma, rf) that the notebook took from globals passed as arguments. ``allocate_shares`` is new.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

TRADING_DAYS = 252
ann = np.sqrt(TRADING_DAYS)


def annualised_stats(wvec, mu, Sigma, rf=0.0):
    """Annualised expected return, volatility and Sharpe ratio of weights `wvec` (notebook 02, B2).

    Args:
        wvec: portfolio weights.
        mu, Sigma: daily mean vector and covariance matrix.
        rf: annual risk-free rate used in the Sharpe ratio.

    Returns:
        dict with "Expected return" (w'mu x 252), "Volatility" (sqrt(w'Sigma w) x sqrt(252)) and
        "Sharpe ratio" ((return - rf) / volatility).
    """
    ret = float(wvec @ mu) * TRADING_DAYS
    vol = float(np.sqrt(wvec @ Sigma @ wvec)) * np.sqrt(TRADING_DAYS)
    return {"Expected return": ret, "Volatility": vol, "Sharpe ratio": (ret - rf) / vol}


def risk_contributions(wv, Sigma):
    """Share of portfolio variance from each stock, RC_i = w_i (Sigma w)_i / (w' Sigma w) (notebook 02, A11).

    Returns:
        np.ndarray: one contribution per stock; they sum to 1 (negative = the position reduces risk).
    """
    return wv * (Sigma @ wv) / (wv @ Sigma @ wv)


def allocate_shares(weights, prices, capital, whole_shares=True):
    """Turn weights into share counts for a given capital, with the leftover in cash.

    Args:
        weights: target weight per stock (a pd.Series indexed by ticker; negative = short).
        prices: price per share for the same tickers (a pd.Series), e.g. the last cached close.
        capital: amount of money to allocate.
        whole_shares: True rounds every position towards zero to whole shares (no position exceeds its target);
            False allows fractional shares, so every position matches its target exactly.

    Returns:
        (positions, cash): positions is a DataFrame indexed by ticker with "target weight", "price", "shares",
        "value" (shares x price) and "weight" (value / capital); cash = capital - sum(value), which includes the
        proceeds of short positions (margin and borrowing costs are ignored).

    Raises:
        ValueError: missing, non-finite or non-positive prices, or non-finite weights or capital.
    Issues warnings.warn naming any ticker whose nonzero weight rounds to 0 whole shares.
    """
    w = pd.Series(weights, dtype=float)
    p = pd.Series(prices, dtype=float).reindex(w.index)
    if p.isna().any():
        raise ValueError(f"No price for {list(p.index[p.isna()])}.")
    if not (np.isfinite(p).all() and (p > 0).all()):
        raise ValueError("Prices must be finite and positive.")
    if not (np.isfinite(w).all() and np.isfinite(capital)):
        raise ValueError("Weights and capital must be finite.")
    raw = w * capital / p
    shares = np.trunc(raw) if whole_shares else raw
    if whole_shares:
        lost = list(w.index[(w != 0) & (shares == 0)])
        if lost:
            warnings.warn(f"Weights of {lost} round to 0 whole shares at this capital; those positions are not held.",
                          stacklevel=2)
    value = shares * p
    positions = pd.DataFrame({"target weight": w, "price": p, "shares": shares + 0.0, "value": value + 0.0,
                              "weight": value / capital})
    return positions, float(capital - value.sum())


# ---------------------------------------------------------------- helpers for the app (phase 2)
def estimate_moments(returns):
    """Daily mean vector and covariance matrix, exactly as the notebooks compute them (Part 1, step 1e).

    Args:
        returns: daily returns, dates x stocks, without missing values.

    Returns:
        (mu, Sigma): returns.mean() and returns.cov() as numpy arrays.
    """
    return returns.mean().to_numpy(), returns.cov().to_numpy()


def equal_weights(n):
    """The equal-weight benchmark: n weights of 1/n."""
    return np.full(n, 1.0 / n)


def exposure(w):
    """Net exposure sum(w) and gross exposure sum(|w|) of a set of weights."""
    w = np.asarray(w, dtype=float)
    return {"net": float(w.sum()), "gross": float(np.abs(w).sum())}


def portfolio_returns(returns, w):
    """Daily portfolio returns w'r_t with constant weights (dates x stocks table times the weight vector)."""
    return pd.Series(returns.to_numpy() @ np.asarray(w, dtype=float), index=returns.index, name="portfolio")


def tracking_stats(portfolio, benchmark):
    """Annualised tracking error and correlation of a daily return series against a benchmark (notebook 04, A7).

    Returns:
        dict with "tracking error" (std of the daily difference, ddof = 1, x sqrt(252)) and "correlation".
    """
    rp, fk = np.asarray(portfolio, dtype=float), np.asarray(benchmark, dtype=float)
    return {"tracking error": float(np.std(rp - fk, ddof=1)) * ann, "correlation": float(np.corrcoef(rp, fk)[0, 1])}


def asset_stats(returns):
    """Annualised mean return (mean x 252) and volatility (std x sqrt(252)) of each stock (notebook 02: mu, vol_ann).

    Returns:
        DataFrame indexed by ticker with "annualised mean return" and "annualised volatility".
    """
    return pd.DataFrame({"annualised mean return": returns.mean() * TRADING_DAYS,
                         "annualised volatility": returns.std() * ann})


def correlation_matrix(returns):
    """Correlation matrix of the daily returns (notebook 02, the A2 diagnostics: R = returns.corr())."""
    return returns.corr()
