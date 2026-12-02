"""Global minimum-variance portfolio. Copied from notebook 02 (the cell after A8)."""
from __future__ import annotations

import warnings

import numpy as np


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
