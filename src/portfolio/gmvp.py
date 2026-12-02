"""Global minimum-variance portfolio. Copied from notebook 02 (the cell after A8)."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd


ILL_CONDITIONED = 1e10

def gmvp_weights(Sigma):
    """GMVP weights w = Sigma^{-1} 1 / (1' Sigma^{-1} 1), computed exactly as in A6-A8.

    Args:
        Sigma: covariance matrix (N x N, N >= 2), symmetric and finite; array-like.

    Returns:
        np.ndarray: the N weights, summing to 1 (negative = short position).

    Raises:
        ValueError: not square, fewer than 2 stocks, non-finite values, not symmetric, or (numerically) singular.
    Issues warnings.warn if the condition number exceeds ILL_CONDITIONED.
    """
    S = np.asarray(Sigma, dtype=float)
    if S.ndim != 2 or S.shape[0] != S.shape[1]:
        raise ValueError(f"Sigma must be a square matrix, got shape {S.shape}.")
    if S.shape[0] < 2:
        raise ValueError(f"Sigma must cover at least 2 stocks, got {S.shape[0]}.")
    if not np.isfinite(S).all():
        raise ValueError("Sigma contains non-finite values (NaN or inf).")
    scale = float(np.abs(S).max())
    if scale == 0.0:
        raise ValueError("Sigma is the zero matrix, which is singular.")
    if not np.allclose(S, S.T, rtol=1e-8, atol=1e-10 * scale):
        raise ValueError("Sigma must be symmetric.")

    cond = float(np.linalg.cond(S))
    if not np.isfinite(cond) or cond > 1.0 / np.finfo(float).eps:
        raise ValueError(f"Sigma is numerically singular (condition number {cond:.2e}); the GMVP is not defined. "
                         "Remove duplicate or collinear tickers, or use a longer sample.")
    if cond > ILL_CONDITIONED:
        warnings.warn(f"Sigma is ill-conditioned (condition number {cond:.2e}); GMVP weights may be unstable.",
                      stacklevel=2)

    try:
        x = np.linalg.solve(S, np.ones(S.shape[0]))      # A6/A7: raw weights, Sigma x = 1
    except np.linalg.LinAlgError as exc:
        raise ValueError("Sigma is singular; the GMVP is not defined.") from exc
    total = float(x.sum())                                # 1' Sigma^{-1} 1
    if not np.isfinite(total) or total == 0.0:
        raise ValueError("The sum of the raw weights is zero or non-finite; the GMVP is not defined.")
    return x / total


def volatility_comparison(returns, w):
    """GMVP volatility against equal weight and the calmest single stock (notebook 02, A12, first three rows).

    Args:
        returns: daily simple returns, dates x stocks (the GMVP was estimated from them).
        w: GMVP weights in the column order of `returns`.

    Returns:
        pd.Series "annualised volatility" indexed by "calmest single stock (<ticker>)", "equal-weight portfolio"
        and "GMVP", computed as in A12: stock volatility = std x sqrt(252), portfolio volatility =
        sqrt(w' Sigma w x 252) with Sigma = returns.cov().
    """
    Sigma = returns.cov().to_numpy()
    n = Sigma.shape[0]
    w = np.asarray(w, dtype=float)
    w_eq = np.full(n, 1.0 / n)
    vol_ann = returns.std() * np.sqrt(252)
    lowest_i = int(np.argmin(vol_ann.to_numpy()))
    vol_gm = float(np.sqrt(float(w @ Sigma @ w) * 252))
    vol_ew = float(np.sqrt(float(w_eq @ Sigma @ w_eq) * 252))
    return pd.Series([float(vol_ann.iloc[lowest_i]), vol_ew, vol_gm],
                     index=[f"calmest single stock ({returns.columns[lowest_i]})", "equal-weight portfolio", "GMVP"],
                     name="annualised volatility")
